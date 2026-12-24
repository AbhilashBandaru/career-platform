"""Document rules. Every lookup is limited to the owner."""
import uuid

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai import embeddings
from app.core.errors import ApiError
from app.documents import answering, chunking, search
from app.documents.models import Collection, Document, Message
from app.files.models import FileText, StoredFile, Task

MAX_COLLECTIONS = 20
BATCH = 32


def _missing() -> ApiError:
    return ApiError(404, "not_found", "Not found.")


def _collection(db: Session, user_id: uuid.UUID, collection_id: uuid.UUID) -> Collection:
    found = db.scalar(select(Collection).where(Collection.id == collection_id, Collection.user_id == user_id))
    if not found:
        raise _missing()
    return found


def _document(db: Session, user_id: uuid.UUID, collection_id: uuid.UUID, document_id: uuid.UUID) -> Document:
    _collection(db, user_id, collection_id)
    found = db.scalar(select(Document).where(Document.id == document_id,
                                             Document.collection_id == collection_id))
    if not found:
        raise _missing()
    return found


def _state(db: Session, column, value: uuid.UUID) -> dict:
    task = db.scalar(select(Task).where(column == value).order_by(Task.created_at.desc()).limit(1))
    return {"status": task.status, "error": task.error} if task else {"status": "failed", "error": None}


def view(db: Session, user_id: uuid.UUID, collection_id: uuid.UUID) -> dict:
    collection = _collection(db, user_id, collection_id)
    documents = db.execute(
        select(Document, StoredFile.name).join(StoredFile, StoredFile.id == Document.file_id)
        .where(Document.collection_id == collection.id).order_by(Document.created_at))
    messages = db.scalars(select(Message).where(Message.collection_id == collection.id)
                          .order_by(Message.created_at.desc()).limit(50))
    return {
        "id": str(collection.id), "name": collection.name,
        "documents": [{"id": str(d.id), "file_id": str(d.file_id), "name": name,
                       **_state(db, Task.document_id, d.id)} for d, name in documents],
        "messages": [{"id": str(m.id), "question": m.question, "answer": m.answer,
                      "citations": m.citations or [], **_state(db, Task.message_id, m.id)}
                     for m in messages],
    }


def list_collections(db: Session, user_id: uuid.UUID) -> list[dict]:
    rows = db.scalars(select(Collection).where(Collection.user_id == user_id).order_by(Collection.created_at))
    return [{"id": str(c.id), "name": c.name} for c in rows]


def create_collection(db: Session, user_id: uuid.UUID, name: str) -> dict:
    count = db.scalar(select(func.count()).select_from(Collection).where(Collection.user_id == user_id))
    if count >= MAX_COLLECTIONS:
        raise ApiError(409, "collection_limit", "Collection limit reached.")
    collection = Collection(user_id=user_id, name=name)
    db.add(collection)
    db.commit()
    return view(db, user_id, collection.id)


def delete_collection(db: Session, user_id: uuid.UUID, collection_id: uuid.UUID) -> None:
    db.delete(_collection(db, user_id, collection_id))
    db.commit()


def add_document(db: Session, user_id: uuid.UUID, collection_id: uuid.UUID, file_id: uuid.UUID) -> dict:
    collection = _collection(db, user_id, collection_id)
    file = db.scalar(select(StoredFile).where(StoredFile.id == file_id, StoredFile.user_id == user_id))
    if not file:
        raise _missing()
    if not db.get(FileText, file.id):
        raise ApiError(409, "not_ready", "Wait until the file is ready.")
    document = Document(collection_id=collection.id, file_id=file.id)
    db.add(document)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "duplicate_document", "That file is already in this collection.") from None
    db.add(Task(type="index", document_id=document.id))
    db.commit()
    return view(db, user_id, collection_id)


def retry_document(db: Session, user_id: uuid.UUID, collection_id: uuid.UUID, document_id: uuid.UUID) -> dict:
    document = _document(db, user_id, collection_id, document_id)
    if _state(db, Task.document_id, document.id)["status"] != "failed":
        raise ApiError(409, "not_failed", "Only a failed document can be retried.")
    db.add(Task(type="index", document_id=document.id))
    db.commit()
    return view(db, user_id, collection_id)


def _forget_answers(db: Session, document_ids: list[uuid.UUID]) -> None:
    """Answers quote their sources, so they are removed with the document."""
    for document_id in document_ids:
        db.execute(text("DELETE FROM messages WHERE citations @> CAST(:match AS jsonb)"),
                   {"match": f'[{{"document_id": "{document_id}"}}]'})


def forget_file(db: Session, file_id: uuid.UUID) -> None:
    """Called before a file is deleted."""
    _forget_answers(db, list(db.scalars(select(Document.id).where(Document.file_id == file_id))))


def remove_document(db: Session, user_id: uuid.UUID, collection_id: uuid.UUID, document_id: uuid.UUID) -> None:
    document = _document(db, user_id, collection_id, document_id)
    _forget_answers(db, [document.id])
    db.delete(document)  # its chunks are removed by the database
    db.commit()


def ask(db: Session, user_id: uuid.UUID, collection_id: uuid.UUID, question: str) -> dict:
    collection = _collection(db, user_id, collection_id)
    documents = view(db, user_id, collection.id)["documents"]
    if not any(d["status"] == "succeeded" for d in documents):
        raise ApiError(409, "no_documents", "Add a document and wait until it is ready.")
    message = Message(collection_id=collection.id, question=question.strip())
    db.add(message)
    db.flush()
    db.add(Task(type="answer", message_id=message.id))
    db.commit()
    return view(db, user_id, collection_id)


def index_document(db: Session, document_id: uuid.UUID) -> None:
    """Worker: split, embed and store. Running it again replaces the old chunks."""
    document = db.get(Document, document_id)
    if not document:
        return
    stored = db.get(FileText, document.file_id)
    chunks = chunking.split(stored.pages)
    db.commit()  # embedding is slow; hold no transaction
    vectors = []
    for start in range(0, len(chunks), BATCH):
        vectors += embeddings.embed_passages([c[1] for c in chunks[start:start + BATCH]])
    if not db.get(Document, document_id, with_for_update=True, populate_existing=True):
        return
    db.execute(text("DELETE FROM chunks WHERE document_id = :d"), {"d": document_id})
    for (page, content), vector in zip(chunks, vectors, strict=True):
        db.execute(text("INSERT INTO chunks (document_id, page, text, embedding) "
                        "VALUES (:d, :p, :t, CAST(:e AS vector))"),
                   {"d": document_id, "p": page, "t": content, "e": str(vector)})
    db.commit()


def answer_message(db: Session, message_id: uuid.UUID) -> None:
    """Worker: retrieve passages and write the answer."""
    message = db.get(Message, message_id)
    if not message:
        return
    question = message.question
    passages = search.search(db, message.collection_id, question)
    db.commit()
    reply, cited = answering.answer(question, passages)
    # A cited document may have been removed while the model was writing.
    for p in cited:
        if not db.get(Document, p["document_id"], with_for_update=True, populate_existing=True):
            reply, cited = answering.NOT_FOUND, []
            break
    message = db.get(Message, message_id, populate_existing=True)
    if message:
        message.answer = reply
        message.citations = [{"document_id": str(p["document_id"]), "file": p["name"],
                              "page": p["page"], "excerpt": p["text"][:600]} for p in cited]
    db.commit()


def export_documents(db: Session, user_id: uuid.UUID) -> list[dict]:
    return [view(db, user_id, uuid.UUID(c["id"])) for c in list_collections(db, user_id)]
