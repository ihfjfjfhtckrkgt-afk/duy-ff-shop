"""Scheduled SQLite backup for DUY FF SHOP. Run from cron/task scheduler."""
import os, sqlite3
from pathlib import Path
from datetime import datetime
root=Path(__file__).resolve().parent
url=os.getenv('DATABASE_URL','sqlite:///shop.db')
if not url.startswith('sqlite:///'): raise SystemExit('SQLite only; use pg_dump for PostgreSQL.')
db_path=Path(url.replace('sqlite:///',''))
if not db_path.is_absolute(): db_path=root/'instance'/db_path
if not db_path.exists(): raise SystemExit(f'Database not found: {db_path}')
out_dir=Path(os.getenv('BACKUP_DIR',str(root/'backups'))); out_dir.mkdir(parents=True,exist_ok=True)
target=out_dir/f"shop-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
with sqlite3.connect(str(db_path)) as source, sqlite3.connect(str(target)) as dest: source.backup(dest)
keep=int(os.getenv('BACKUP_KEEP','30'))
for old in sorted(out_dir.glob('shop-*.db'),key=lambda f:f.stat().st_mtime,reverse=True)[keep:]: old.unlink(missing_ok=True)
print(f'Backup created: {target}')
