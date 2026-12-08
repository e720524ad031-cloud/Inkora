
from database import get_connection

try:
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("DESCRIBE articles")

    columns = cursor.fetchall()

    print("INKORA Articles Table:")
    for column in columns:
        print(column)

    cursor.close()
    connection.close()

except Exception as e:
    print("Error:", e)
