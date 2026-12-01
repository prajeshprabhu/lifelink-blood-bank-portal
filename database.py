import os
import re
import mysql.connector
from mysql.connector import errorcode
from config import Config


def get_connection():
    return mysql.connector.connect(**Config.MYSQL)


def initialize_schema():
    settings = dict(Config.MYSQL)
    database_name = settings["database"]
    if not re.fullmatch(r"[A-Za-z0-9_]+", database_name):
        raise ValueError("MYSQL_DATABASE may contain only letters, numbers, and underscores")

    try:
        conn = mysql.connector.connect(**settings)
    except mysql.connector.Error as exc:
        if exc.errno != errorcode.ER_BAD_DB_ERROR:
            raise

        server_settings = dict(settings)
        server_settings.pop("database")
        conn = mysql.connector.connect(**server_settings)
        try:
            cursor = conn.cursor()
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{database_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            conn.commit()
        finally:
            conn.close()
        conn = mysql.connector.connect(**settings)

    try:
        cursor = conn.cursor()
        schema_path = os.path.join(os.path.dirname(__file__), "database", "schema.sql")
        with open(schema_path, "r", encoding="utf-8") as schema_file:
            for statement in schema_file.read().split(";"):
                statement = statement.strip()
                if statement:
                    cursor.execute(statement)
        for column, definition in (
            (
                "latitude",
                "DECIMAL(18, 15) NOT NULL DEFAULT 13.0688",
            ),
            (
                "longitude",
                "DECIMAL(18, 15) NOT NULL DEFAULT 74.9936",
            ),
        ):
            cursor.execute(
                "SELECT COUNT(*) AS column_count FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s",
                (database_name, "blood_bank_profile", column),
            )
            if cursor.fetchone()[0] == 0:
                cursor.execute(
                    "ALTER TABLE blood_bank_profile ADD COLUMN "
                    f"{column} {definition}"
                )
            else:
                cursor.execute(
                    "ALTER TABLE blood_bank_profile MODIFY COLUMN "
                    f"{column} {definition}"
                )
        profile_values = (
            Config.DEFAULT_BLOOD_BANK_NAME,
            Config.DEFAULT_BLOOD_BANK_EMAIL,
            Config.DEFAULT_BLOOD_BANK_PHONE,
            Config.DEFAULT_BLOOD_BANK_ADDRESS,
            Config.DEFAULT_BLOOD_BANK_CITY,
            Config.DEFAULT_BLOOD_BANK_STATE,
            Config.DEFAULT_BLOOD_BANK_LATITUDE,
            Config.DEFAULT_BLOOD_BANK_LONGITUDE,
        )
        cursor.execute("SELECT id FROM blood_bank_profile ORDER BY id LIMIT 1")
        existing_profile = cursor.fetchone()
        if existing_profile:
            cursor.execute(
                """
                UPDATE blood_bank_profile
                SET blood_bank_name=%s, email=%s, phone=%s, address=%s,
                    city=%s, state=%s, latitude=%s, longitude=%s
                WHERE id=%s
                """,
                profile_values + (existing_profile[0],),
            )
        else:
            cursor.execute(
                """
                INSERT INTO blood_bank_profile
                    (blood_bank_name, email, phone, address, city, state,
                     latitude, longitude)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                profile_values,
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_all(query, params=None):
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params or ())
        return cursor.fetchall()
    finally:
        conn.close()


def fetch_one(query, params=None):
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params or ())
        return cursor.fetchone()
    finally:
        conn.close()


def execute(query, params=None):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, params or ())
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()
