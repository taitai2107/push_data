from zk import ZK
from datetime import date, timedelta
import mysql.connector
from mysql.connector import Error


DB_CONFIG = {
    'host': '172.28.63.32', 
    'user': 'admin', 
    'password': '123456',  
    'database': 'cham_cong_db'
}

machines = [
    {"ip": "10.18.8.111", "port": 4370, "password": 888888, "type": "IN",  "name": "Máy 1-VPTD-Vào"},
    {"ip": "10.18.8.103", "port": 4370, "password": 0,      "type": "OUT", "name": "Máy 2-VPTD-Ra"}
]


today = date.today()
yesterday = today - timedelta(days=1)
print(f"--- ĐANG TỔNG HỢP DỮ LIỆU CHẤM CÔNG NGÀY: {yesterday} ---")

daily_records = {}

for machine in machines:
    ip = machine['ip']
    pwd = machine['password']
    m_type = machine['type']
    m_name = machine['name']
    
    zk = ZK(ip, port=machine['port'], timeout=5, password=pwd, force_udp=False, ommit_ping=False)
    conn = None
    
    try:
        print(f"\n[*] Đang kết nối {m_name} ({ip})...")
        conn = zk.connect()
        
        # Kéo danh sách user để lấy tên
        users = conn.get_users()
        for u in users:
            uid = u.user_id.strip()
            if uid not in daily_records:
                daily_records[uid] = {'name': u.name, 'time_in': None, 'time_out': None}
        
        attendances = conn.get_attendance()
        log_count = 0
        
        for att in attendances:
            if att.timestamp.date() == yesterday:
                uid = att.user_id.strip()
                record_time = att.timestamp
                
                # Bắt lỗi nếu có bản ghi log nhưng nhân viên chưa được đồng bộ tên
                if uid not in daily_records:
                     daily_records[uid] = {'name': 'Unknown', 'time_in': None, 'time_out': None}

                if m_type == "IN":
                    current_in = daily_records[uid]['time_in']
                    if current_in is None or record_time < current_in:
                        daily_records[uid]['time_in'] = record_time
                        
                elif m_type == "OUT":
                    current_out = daily_records[uid]['time_out']
                    if current_out is None or record_time > current_out:
                        daily_records[uid]['time_out'] = record_time
                        
                log_count += 1
                
        print(f"-> Đã xử lý {log_count} dòng log hợp lệ từ {m_name}")

    except Exception as e:
        print(f"-> [LỖI] Không thể kết nối {m_name}: {e}")
    finally:
        if conn:
            conn.disconnect()



print("\n=== KẾT QUẢ VÀ LƯU DATABASE ===")
db_conn = None
try:
    # Kết nối MySQL
    db_conn = mysql.connector.connect(**DB_CONFIG)
    if db_conn.is_connected():
        cursor = db_conn.cursor()
        

        sql_insert_query = """
            INSERT INTO attendance_records (user_id, employee_name, record_date, time_in, time_out)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                employee_name = VALUES(employee_name),
                time_in = VALUES(time_in),
                time_out = VALUES(time_out)
        """
        
        records_to_insert = []
        for uid, data in daily_records.items():
            if data['time_in'] is not None or data['time_out'] is not None:
                # In ra màn hình để theo dõi
                str_in = data['time_in'].strftime('%H:%M:%S') if data['time_in'] else "---"
                str_out = data['time_out'].strftime('%H:%M:%S') if data['time_out'] else "---"
                print(f"Mã: {uid:<4} | Tên: {data['name']:<25} | VÀO: {str_in} | RA: {str_out}")
                
                # Đưa vào list để lưu DB
                records_to_insert.append((
                    uid,
                    data['name'],
                    yesterday,
                    data['time_in'],
                    data['time_out']
                ))
 
        if records_to_insert:
            cursor.executemany(sql_insert_query, records_to_insert)
            db_conn.commit()
            print(f"\n[THÀNH CÔNG] Đã lưu/cập nhật {cursor.rowcount} bản ghi vào MySQL Database!")
        else:
            print("\n[THÔNG BÁO] Không có dữ liệu chấm công nào của ngày hôm qua để lưu.")

except Error as e:
    print(f"\n[LỖI DATABASE] Có lỗi xảy ra khi làm việc với MySQL: {e}")
finally:
    if db_conn and db_conn.is_connected():
        cursor.close()
        db_conn.close()