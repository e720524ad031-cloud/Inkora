
import os
import pymysql

def get_connection():
    connection = pymysql.connect(
        host="localhost",
        user="inkora_app",
        password=os.environ["INKORA_DB_PASSWORD"],
        database="inkora_db",
        port=3306,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor
    )

    return connection
