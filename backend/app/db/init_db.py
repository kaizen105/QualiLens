from app.db.session import engine
from app.models.complaint import Base

def init_db():
    """
    Initializes the database by creating all tables defined in the metadata.
    
    Why this function?
    For a production app, we would use Alembic migrations. However, for scaffolding
    and this initial iteration, `Base.metadata.create_all` is the fastest way to 
    get the Postgres tables matching our models.
    """
    Base.metadata.create_all(bind=engine)

if __name__ == "__main__":
    init_db()
    print("Database tables initialized.")
