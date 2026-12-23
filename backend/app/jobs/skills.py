"""Curated skill catalogue: canonical names, other spellings and related skills."""
import re

# canonical name | other spellings
CATALOGUE = """
python|
java|core java
javascript|js,es6,ecmascript
typescript|ts
c|
c++|cpp
c#|csharp,c sharp
go|golang
r|
php|
ruby|
kotlin|
swift|
sql|structured query language
html|html5
css|css3
react|react.js,reactjs
angular|angularjs
vue|vue.js,vuejs
node.js|node,nodejs
express|express.js,expressjs
next.js|nextjs
django|
flask|
fastapi|fast api
spring boot|springboot,spring
.net|dotnet,asp.net
postgresql|postgres
mysql|
sqlite|
mongodb|mongo
redis|
rest api|rest,restful,rest apis,restful apis
graphql|
git|
github|
linux|unix
bash|shell scripting
docker|
kubernetes|k8s
aws|amazon web services
azure|microsoft azure
gcp|google cloud
ci/cd|cicd,continuous integration
jenkins|
terraform|
pytest|
junit|
selenium|
unit testing|automated testing
pandas|
numpy|
excel|microsoft excel
power bi|powerbi
tableau|
statistics|
machine learning|ml
deep learning|
nlp|natural language processing
scikit-learn|sklearn
tensorflow|
pytorch|
figma|
data structures|data structures and algorithms,dsa
oop|object oriented programming,object-oriented programming
agile|scrum
communication|communication skills
"""

# Knowing one of a group is partial credit for another in the same group.
RELATED = [
    {"postgresql", "mysql", "sqlite", "sql"}, {"react", "angular", "vue"},
    {"django", "flask", "fastapi"}, {"aws", "azure", "gcp"}, {"javascript", "typescript"},
    {"pytest", "junit", "unit testing", "selenium"}, {"tensorflow", "pytorch"},
    {"power bi", "tableau", "excel"}, {"github", "git"}, {"docker", "kubernetes"},
]

ALIASES: dict[str, str] = {}
for _line in CATALOGUE.strip().splitlines():
    _name, _others = _line.split("|")
    for _spelling in [_name, *filter(None, _others.split(","))]:
        ALIASES[_spelling] = _name


def canonical(skill: str) -> str:
    cleaned = " ".join(skill.lower().split()).strip(" .,:;")
    return ALIASES.get(cleaned, cleaned)


def spellings(name: str) -> list[str]:
    return [alias for alias, target in ALIASES.items() if target == name] or [name]


def related(name: str) -> set[str]:
    return {other for group in RELATED if name in group for other in group} - {name}


def mentions(text: str, name: str) -> bool:
    """Is the skill named in a sentence? Very short names (c, r, go) are too ambiguous."""
    if len(name) <= 2:
        return False
    lowered = text.lower()
    return any(
        re.search(rf"(?<![a-z0-9+#]){re.escape(s)}(?![a-z0-9+#])", lowered)
        for s in spellings(name) if len(s) > 2
    )
