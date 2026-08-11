import pymysql

try:
    conn = pymysql.connect(
        host="gateway01.ap-northeast-1.prod.aws.tidbcloud.com",
        port=4000,
        user="2FLnWUShdcP2kbX.root",
        password="FidZUxFoGb9AVwPl",
        database="test",
        ssl={
            "ca": r"C:\Sarvesh\python\AI Resume Analyzer\certs\isrgrootx1.pem"
        }
    )

    print("✅ Connected successfully!")
    conn.close()

except Exception as e:
    import traceback
    traceback.print_exc()