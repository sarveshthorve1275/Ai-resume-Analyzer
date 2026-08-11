# test_sqlalchemy.py

from sqlalchemy import create_engine, text

engine = create_engine(
    "mysql+pymysql://2FLnWUShdcP2kbX.root:"
    "FidZUxFoGb9AVwPl@"
    "gateway01.ap-northeast-1.prod.aws.tidbcloud.com:4000/test",
    connect_args={
        "ssl_ca": r"C:\Sarvesh\python\AI Resume Analyzer\certs\isrgrootx1.pem"
    }
)

with engine.connect() as conn:
    result = conn.execute(text("SELECT 1"))
    print(result.scalar())