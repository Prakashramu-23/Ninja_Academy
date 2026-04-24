import mysql.connector

def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Prakash@.123", 
        database="ninja_academy"
    )