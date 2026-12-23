import ast, json, sqlite3, io, zipfile, re
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, ValidationError
from app.directory import local
from app.database import connect
from app.providers.factory import get_provider
from app.providers import google_ai

router = APIRouter(prefix="/api/apps", dependencies=[Depends(local)])
root = Path(__file__).parent / "export"
names = ["index.html", "style.css", "app.js", "server.py", "schema.sql"]


class Column(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    type: Literal["text", "number", "date"] = "text"


class Page(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    fields: list[Column] = Field(min_length=1, max_length=10)


class Plan(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    description: str = Field(max_length=400)
    accent: str = Field(pattern="^#[0-9a-fA-F]{6}$")
    pages: list[Page] = Field(min_length=1, max_length=8)


class Task(BaseModel):
    brief: str = Field(min_length=3, max_length=4000)
    model: str = Field(min_length=1, max_length=200)


class Draft(BaseModel):
    files: dict[str, str]
    revision: int = 0
    id: int | None = None


def parse(raw):
    try:
        plan = Plan.model_validate_json(raw)
        for group in [plan.pages] + [p.fields for p in plan.pages]:
            if len({f.name.strip().lower() for f in group if f.name.strip()}) != len(
                group
            ):
                raise ValueError
        return plan
    except ValidationError as e:
        issue = e.errors()[0]
        raise HTTPException(
            422, "Plan " + ".".join(map(str, issue["loc"])) + " " + issue["msg"]
        )
    except ValueError:
        raise HTTPException(
            422, "Give every page and field a distinct, non-empty name."
        )


@router.post("/plan")
async def plan(task: Task):
    guide = """Design a local record-management application. Return only JSON like {"title":"Study","description":"Track learning","accent":"#aaffcc","pages":[{"name":"Courses","fields":[{"name":"Title","type":"text"}]}]}. Design 2-5 distinct useful pages with 2-6 fields each. Types are text, number or date. Use a light hex accent. No code or commentary."""
    reply = google_ai.reply if google_ai.is_google(task.model) else get_provider().reply
    try:
        raw = await reply([dict(role="user", content=task.brief)], guide, task.model)
    except Exception:
        raise HTTPException(
            502, "Planning failed. Check the selected model or edit the manual plan."
        ) from None
    return parse(raw[raw.find("{") : raw.rfind("}") + 1])


@router.post("/build")
def build(plan: Plan):
    files = {n: (root / n).read_text(encoding="utf8") for n in names}
    files["plan.json"] = parse(plan.model_dump_json()).model_dump_json(indent=2)
    return Draft(files=files)


def check(draft):
    files = draft.files
    if (
        set(files) != set(names + ["plan.json"])
        or sum(map(len, files.values())) > 400000
    ):
        raise HTTPException(
            422, "Expected six project files under 400k characters combined."
        )
    plan = parse(files["plan.json"])
    try:
        ast.parse(files["server.py"])
    except (SyntaxError, ValueError, RecursionError) as e:
        raise HTTPException(
            422, f"server.py line {getattr(e,'lineno','?')} · Check Python syntax."
        )
    for item in ["style.css", "app.js", "<form", "<nav", 'id="rows"']:
        if item not in files["index.html"]:
            raise HTTPException(422, "Missing HTML reference " + item)
    if not files["app.js"].strip() or not files["style.css"].strip():
        raise HTTPException(422, "Empty JavaScript or stylesheet")
    if files["schema.sql"] != (root / "schema.sql").read_text(encoding="utf8"):
        raise HTTPException(422, "Keep the generated schema unchanged for this export.")
    return plan


@router.post("/check")
def inspect(draft: Draft):
    plan = check(draft)
    return dict(
        message=f"{len(plan.pages)} pages · Plan, Python syntax, HTML references and schema checked. Runtime untested."
    )


def ensure(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS app_projects(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,revision INTEGER NOT NULL,files TEXT NOT NULL)"
    )


@router.get("")
def listing():
    with connect() as db:
        ensure(db)
        return [
            dict(r)
            for r in db.execute(
                "SELECT id,title,revision FROM app_projects ORDER BY id DESC"
            )
        ]


@router.get("/{pid}")
def read(pid: int):
    with connect() as db:
        ensure(db)
        row = db.execute("SELECT * FROM app_projects WHERE id=?", (pid,)).fetchone()
        if not row:
            raise HTTPException(404, "Unknown project")
        return Draft(id=pid, revision=row["revision"], files=json.loads(row["files"]))


@router.post("")
def save(draft: Draft):
    plan = check(draft)
    args = (plan.title, json.dumps(draft.files))
    with connect() as db:
        ensure(db)
        if draft.id is None:
            draft.id = db.execute(
                "INSERT INTO app_projects(title,files,revision) VALUES (?,?,1)", args
            ).lastrowid
        elif not db.execute(
            "UPDATE app_projects SET title=?,files=?,revision=revision+1 WHERE id=? AND revision=?",
            args + (draft.id, draft.revision),
        ).rowcount:
            raise HTTPException(409, "Another edit was saved. Reopen or save a copy.")
        draft.revision = db.execute(
            "SELECT revision FROM app_projects WHERE id=?", (draft.id,)
        ).fetchone()[0]
        return draft


@router.post("/zip")
def export(draft: Draft):
    check(draft)
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
        for filename, data in draft.files.items():
            z.writestr(filename, data)
        z.writestr(
            "START.cmd", '@echo off\r\ncd /d "%~dp0"\r\npy -3.12 server.py || pause\r\n'
        )
        z.writestr(
            "README.txt",
            "Review code before running. Extract into a fresh folder. Use Python 3.12 (python server.py) or START.cmd. Local single-user app. Keep data.db private. Page and field order define storage. Do not reorder fields on existing databases.",
        )
    return Response(stream.getvalue(), media_type="application/zip")
