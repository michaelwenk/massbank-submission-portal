from app.db.session import engine

print(engine)

with engine.connect() as conn:
    print("PostgreSQL connection successful")