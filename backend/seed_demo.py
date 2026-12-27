"""Create local demo data. Safe: creates only local SQLite records."""
from app import db, init_db
import uuid
init_db()
with db() as c:
    loc = c.execute("SELECT id FROM locations WHERE name='JUICED Demo Venue'").fetchone()
    if not loc:
        lid=str(uuid.uuid4())
        c.execute("INSERT INTO locations(id,name) VALUES(?,?)",(lid,"JUICED Demo Venue"))
    else: lid=loc["id"]
    m=c.execute("SELECT id FROM machines WHERE public_code='JUICED-DEMO-01'").fetchone()
    if not m:
        mid=str(uuid.uuid4())
        c.execute("INSERT INTO machines(id,public_code,display_name,location_id,status,adapter_type) VALUES(?,?,?,?,?,?)",(mid,"JUICED-DEMO-01","JUICED Demo Kiosk",lid,"offline","disabled"))
    else: mid=m["id"]
    # Keep demo pricing aligned with the JUICED launch defaults.
    # Existing saved prices are preserved; only missing durations are added.
    default_prices = [(15,300),(30,600),(60,800),(1440,2000)]
    for minutes, amount in default_prices:
        existing = c.execute("SELECT id FROM pricing_rules WHERE machine_id=? AND duration_minutes=?",(mid,minutes)).fetchone()
        if not existing:
            c.execute("INSERT INTO pricing_rules(id,machine_id,duration_minutes,amount_minor,currency) VALUES(?,?,?,?,?)",(str(uuid.uuid4()),mid,minutes,amount,"USD"))
    c.commit()
print("Demo seed ready: 15m $3, 30m $6, 1h $8, 24h $20 (existing saved prices preserved)")
