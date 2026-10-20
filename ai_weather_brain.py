import socket
import requests
import re
import time
import traceback

# ====== 1. 基础配置 ======
UID = "1e481d7139da4111b25cc9d4e98eb78f"
TOPIC = "pro004"
DEEPSEEK_API_KEY = "sk-f7039043f2124270bdcb3e59aee2aa3e"  # ⚠️ 请确保这里替换成了你真实的 API Key

def get_ai_advice(temp, humi):
    print(f"👉 收到单片机数据: 温度 {temp}℃, 湿度 {humi}%，正在请求大模型...")
    url = "https://api.deepseek.com/chat/completions"
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
    }
    
    data = {
        "model": "deepseek-chat",
        "messages": [
            {
                "role": "system", 
                "content": "你是一个气象助手。请根据温湿度给出穿衣建议。必须从以下固定短语中选择或组合回答：[宜穿短袖、穿外套、天气热、天气冷]，绝对不要输出其他字，不准有标点符号。"
            },
            {
                "role": "user", 
                "content": f"温度:{temp}度, 湿度:{humi}%"
            }
        ],
        "temperature": 0.3
    }
    
    try:
        # 增加请求超时时间到 15 秒
        response = requests.post(url, headers=headers, json=data, timeout=15)
        
        # 检查 HTTP 状态码（比如 401 代表 Key 错误，402 代表欠费）
        if response.status_code != 200:
            print(f"❌ API 请求失败，状态码: {response.status_code}, 返回内容: {response.text}")
            return "天气热" # 兜底

        raw_advice = response.json()['choices'][0]['message']['content'].strip()
        print(f"💡 AI 原始回复: {raw_advice}")
        
        final_msg = "未知" # 兜底
        if "短袖" in raw_advice:
            final_msg = "A"
        elif "外套" in raw_advice:
            final_msg = "B"
        elif "冷" in raw_advice:
            final_msg = "天气冷"
        elif "热" in raw_advice:
            final_msg = "天气热"
            
        print(f"🎯 过滤后下发内容: {final_msg}")
        return final_msg

    except requests.exceptions.RequestException as e:
        print(f"❌ 网络请求异常 (可能没网或超时): {e}")
        return "天气热" 
    except Exception as e:
        print(f"❌ 解析 AI 数据失败: {e}")
        return "天气热"

def connect_and_listen():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # 【心跳机制】把超时时间设定为 30 秒，触发后自动发送心跳
    client.settimeout(30) 
    
    try:
        print("🔗 正在连接巴法云创客服务器...")
        client.connect(("tcp.bemfa.com", 8344))
        
        sub_cmd = f"cmd=1&uid={UID}&topic={TOPIC}\r\n"
        client.sendall(sub_cmd.encode('utf-8'))
        print(f"✅ 成功订阅主题: {TOPIC}，开始监听单片机...\n")
        
        while True:
            try:
                # 尝试接收数据
                recv_data = client.recv(1024).decode('utf-8', errors='ignore')
                if not recv_data:
                    print("⚠️ 服务器主动断开了连接")
                    break
                    
                if "cmd=0" in recv_data:
                    continue
                    
                if f"topic={TOPIC}" in recv_data and "msg=T:" in recv_data:
                    match = re.search(r"msg=T:(\d+),H:(\d+)", recv_data)
                    if match:
                        temp = match.group(1)
                        humi = match.group(2)
                        
                        advice = get_ai_advice(temp, humi)
                        
                        send_cmd = f"cmd=2&uid={UID}&topic={TOPIC}&msg={advice}\r\n"
                        client.sendall(send_cmd.encode('gbk', errors='ignore'))
                        print(f"📤 已将建议下发给单片机\n{'-'*40}")
                        
            except socket.timeout:
                # 如果 30 秒没收到单片机发来的数据，触发超时，自动发送 ping 心跳包给巴法云保活
                print("💓 30秒无通信，发送心跳包维持连接...")
                client.sendall("ping\r\n".encode('utf-8'))
                
    except Exception as e:
        print(f"⚠️ Socket 通信异常: {e}")
    finally:
        client.close()
        print("🔌 TCP 连接已释放。")

def main():
    # 死循环自动断线重连机制
    while True:
        connect_and_listen()
        print("🔄 5秒后尝试重新连接...\n")
        time.sleep(5)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n🛑 用户手动停止了程序。")
    except Exception as e:
        print("\n🔥 发生未知的毁灭性错误:")
        print(traceback.format_exc())
    finally:
        # 防闪退的绝对核心，程序即使崩溃也会停在这里等你查看报错
        input("\n按回车键 (Enter) 退出程序...")