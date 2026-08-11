from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = (
    "mysql+pymysql://2FLnWUShdcP2kbX.root:"
    "FidZUxFoGb9AVwPl@"
    "gateway01.ap-northeast-1.prod.aws.tidbcloud.com:4000/test"
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={
        "ssl_ca": r"C:\Sarvesh\python\AI Resume Analyzer\certs\isrgrootx1.pem"
    }
)
print("db.py loaded")
print(engine)

SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()