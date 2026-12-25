"""Curated learning data. Links are fixed here so the AI can never invent one.

Hours are rough planning estimates for reaching a working basic level.
"""
# skill: (estimated hours, prerequisites, official or well-known learning page)
LEARNING: dict[str, tuple[int, tuple[str, ...], str]] = {
    "python": (40, (), "https://docs.python.org/3/tutorial/"),
    "java": (50, (), "https://dev.java/learn/"),
    "javascript": (40, ("html",), "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide"),
    "typescript": (20, ("javascript",), "https://www.typescriptlang.org/docs/"),
    "html": (15, (), "https://developer.mozilla.org/en-US/docs/Learn_web_development"),
    "css": (20, ("html",), "https://developer.mozilla.org/en-US/docs/Web/CSS"),
    "sql": (25, (), "https://www.postgresql.org/docs/current/tutorial.html"),
    "postgresql": (15, ("sql",), "https://www.postgresql.org/docs/current/index.html"),
    "mongodb": (15, (), "https://www.mongodb.com/docs/manual/tutorial/getting-started/"),
    "git": (8, (), "https://git-scm.com/book"),
    "linux": (20, (), "https://ubuntu.com/tutorials/command-line-for-beginners"),
    "docker": (16, ("linux",), "https://docs.docker.com/get-started/"),
    "kubernetes": (30, ("docker",), "https://kubernetes.io/docs/tutorials/"),
    "ci/cd": (12, ("git",), "https://docs.github.com/en/actions"),
    "react": (35, ("javascript", "css"), "https://react.dev/learn"),
    "node.js": (25, ("javascript",), "https://nodejs.org/en/learn"),
    "django": (30, ("python",), "https://docs.djangoproject.com/en/stable/intro/"),
    "flask": (15, ("python",), "https://flask.palletsprojects.com/en/stable/tutorial/"),
    "fastapi": (18, ("python",), "https://fastapi.tiangolo.com/tutorial/"),
    "rest api": (10, (), "https://developer.mozilla.org/en-US/docs/Web/HTTP"),
    "pytest": (10, ("python",), "https://docs.pytest.org/en/stable/getting-started.html"),
    "pandas": (20, ("python",), "https://pandas.pydata.org/docs/getting_started/"),
    "numpy": (10, ("python",), "https://numpy.org/doc/stable/user/quickstart.html"),
    "statistics": (30, (), "https://www.khanacademy.org/math/statistics-probability"),
    "machine learning": (50, ("python", "statistics"), "https://developers.google.com/machine-learning/crash-course"),
    "scikit-learn": (20, ("machine learning",), "https://scikit-learn.org/stable/getting_started.html"),
    "deep learning": (50, ("machine learning",), "https://pytorch.org/tutorials/"),
    "pytorch": (25, ("machine learning",), "https://pytorch.org/tutorials/"),
    "tensorflow": (25, ("machine learning",), "https://www.tensorflow.org/tutorials"),
    "aws": (30, ("linux",), "https://docs.aws.amazon.com/"),
    "azure": (30, ("linux",), "https://learn.microsoft.com/training/azure/"),
}
DEFAULT_HOURS = 20


def default_tasks(skill: str) -> list[str]:
    return [f"Learn the basics of {skill}", f"Build a small project that uses {skill}",
            "Write a short README explaining what you built and why"]
