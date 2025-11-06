import mysql.connector
from passlib.hash import bcrypt

# ========== CONFIG ==========
DB_CONFIG = {
    "host": "43.231.65.179",
    "user": "nguyen",
    "password": "EgH8@BdGkE7k7pk",
    "database": "super_matino",
    "port": 3306
}

USERNAME = "admin_mytel"           # user muốn reset
NEW_PASSWORD = "Adminmytel@2025!kkksrj"        # mật khẩu mới bạn muốn đặt
# ============================

def main():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()

        bcrypt_hash = bcrypt.hash(NEW_PASSWORD)

        update_query = """
            UPDATE cms_accounts
            SET password_hash = %s
            WHERE username = %s
        """
        cursor.execute(update_query, (bcrypt_hash, USERNAME))
        conn.commit()

        print(f"[OK] Password for '{USERNAME}' reset successfully.")
        print(f"New bcrypt hash: {bcrypt_hash}")

    except Exception as e:
        print("[ERROR]", e)
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()

if __name__ == "__main__":
    main()
