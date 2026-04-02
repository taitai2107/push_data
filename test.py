from zk import ZK
from datetime import date, timedelta

# 1. Cấu hình danh sách các máy chấm công của công ty
machines = [
    {"ip": "10.18.8.111", "port": 4370, "password": 888888, "type": "IN",  "name": "Máy 1-VPTD-Vào"},
    {"ip": "10.18.8.103", "port": 4370, "password": 0,      "type": "OUT", "name": "Máy 2-VPTD-Ra"}
]

# 2. Lấy ngày hôm qua
today = date.today()
yesterday = today - timedelta(days=1)
print(f"--- ĐANG TỔNG HỢP DỮ LIỆU CHẤM CÔNG NGÀY: {yesterday} ---")

# Tạo Dictionary tổng để gom dữ liệu của toàn bộ nhân viên
# Cấu trúc: { 'Mã_NV': {'name': 'Tên', 'time_in': time, 'time_out': time} }
daily_records = {}

# 3. Chạy vòng lặp qua từng máy để lấy data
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
            # Khởi tạo form dữ liệu trống cho nhân viên nếu chưa có trong dict
            uid = u.user_id.strip()
            if u.user_id not in daily_records:
                daily_records[u.user_id] = {'name': u.name, 'time_in': None, 'time_out': None}
        
        attendances = conn.get_attendance()
        log_count = 0
        
        for att in attendances:
            if att.timestamp.date() == yesterday:
                uid = att.user_id.strip()
                record_time = att.timestamp
                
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

print("\n=== KẾT QUẢ TỔNG HỢP VÀO / RA ===")
for uid, data in daily_records.items():
    if data['time_in'] is not None or data['time_out'] is not None:
        
        str_in = data['time_in'].strftime('%H:%M:%S') if data['time_in'] else "Không có dữ liệu vào"
        str_out = data['time_out'].strftime('%H:%M:%S') if data['time_out'] else "Không có dữ liệu ra"
        
        print(f"Mã: {uid:<4} | Tên: {data['name']:<25} | VÀO: {str_in} | RA: {str_out}")
