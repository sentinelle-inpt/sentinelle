"""Write a migration from the models:  python scripts/make_migration.py 0004 "what changes"

Compares backend/app/models.py with a throwaway SQLite database at the current revision, and adds
row-level security for every new tenant-owned table. Always read the result before committing it.
"""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT / "backend")
sys.path.insert(0, str(ROOT / "backend"))

from alembic import command  # noqa: E402

from app import models  # noqa: E402, F401
from app.core.db import Base  # noqa: E402
from app.core.tenancy import TenantOwned  # noqa: E402
from app.migrate import alembic_config, upgrade  # noqa: E402

rev, message = sys.argv[1:3]
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    url = f"sqlite:///{Path(tmp, 'm.db').as_posix()}"
    upgrade(url)
    slug = re.sub(r"\W+", "_", message.lower()).strip("_")[:40]
    command.revision(alembic_config(url), message, autogenerate=True, rev_id=rev)
    path = next(Path("alembic/versions").glob(f"{rev}_*.py"))
owned = {m.class_.__tablename__ for m in Base.registry.mappers if issubclass(m.class_, TenantOwned)}
text = path.read_text(encoding="utf-8")
up = text.split("def downgrade")[0]
new = [t for t in re.findall(r"op\.create_table\('(\w+)'", up) if t in owned]
if new:
    text = text.replace("from alembic import op\n", "from alembic import op\n\nfrom app.core.rls import protect\n", 1)
    text = text.replace("\n\n\ndef downgrade", f"\n    protect({', '.join(repr(t) for t in new)})\n\n\ndef downgrade", 1)
text = re.sub(r"\n +# ### .*", "", text)
target = path.with_name(f"{rev}_{slug}.py")
path.unlink()
target.write_text(text, encoding="utf-8", newline="\n")
print(target.name, "| protected:", ", ".join(new) or "nothing new")
