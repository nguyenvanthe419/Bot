import requests
import time
import json
import os
import numpy as np
from collections import Counter
from datetime import datetime
from sklearn.neural_network import MLPClassifier

# =========================================
# CONFIG (Giữ nguyên cấu hình của bạn)
# =========================================
BOT_TOKEN = "8998449585:AAFVxULi5bSEVEEoB3anaN25MDtcuKXWPpk"
CHAT_ID = "6279408366"
API_URL = "https://venue-integrate-aged-heavily.trycloudflare.com/api/tx"
TELEGRAM_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

MODEL_FILE = "super_ai_model_v4.json"
LOG_FILE = "bot.log"

last_phien = None
history = []
predict_history = []

# Trọng số tích ứng động ban đầu cho các thuật toán nền tảng
ai_weights = {
    "anti_stubborn": 1.5, "pattern": 1.0, "markov": 1.2, 
    "trend_dynamic": 1.0, "streak": 1.0, "dice_momentum": 1.2, 
    "cycle": 1.0, "bayes_short": 0.8
}

def log(text):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{now}] {text}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f: 
        f.write(line + "\n")

def send_telegram(message):
    data = {"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        r = requests.post(TELEGRAM_URL, data=data, timeout=5)
        if r.status_code == 200: 
            log("✅ Telegram sent")
        else: 
            log(f"❌ Telegram lỗi: {r.text}")
    except Exception as e: 
        log(f"❌ Không gửi được Telegram: {e}")

# =========================================
# 🧠 CẤU TRÚC AI NÂNG CẤP: DEEP LEARNING AGENT
# =========================================
class NeuralNetworkAgent:
    def __init__(self):
        # Mạng Nơ-ron đa tầng (MLP) tự động phát hiện liên kết giữa [Mặt xúc xắc + Tổng điểm] -> Kết quả
        self.model = MLPClassifier(
            hidden_layer_sizes=(64, 32), 
            activation='relu', 
            solver='adam', 
            max_iter=500,
            random_state=42
        )
        self.is_trained = False

    def prepare_data(self, history_data, lookback=8):
        """Chuyển đổi chuỗi lịch sử thành ma trận đầu vào cho AI"""
        if len(history_data) < lookback + 5:
            return None, None
            
        X, y = [], []
        for i in range(len(history_data) - lookback):
            window = history_data[i : i + lookback]
            feature_vector = []
            for h in window:
                res_code = 1 if h["ket_qua"] == "Tài" else 0
                # Đút toàn bộ: Kết quả mã hóa, Tổng điểm và Chi tiết 3 mặt xúc xắc vào bộ nhớ học
                feature_vector.extend([res_code, h["tong"]] + h["xuc_xac"])
            
            X.append(feature_vector)
            next_res = 1 if history_data[i + lookback]["ket_qua"] == "Tài" else 0
            y.append(next_res)
            
        return np.array(X), np.array(y)

    def train_online(self, history_data):
        """Học cuốn chiếu (Re-train) liên tục ngay khi có dữ liệu phiên mới"""
        X, y = self.prepare_data(history_data)
        if X is not None and len(X) > 15:
            try:
                self.model.fit(X, y)
                self.is_trained = True
                return True
            except Exception as e:
                log(f"⚠️ Lỗi cập nhật bộ não Deep Learning: {e}")
        return False

    def predict_next(self, history_data, lookback=8):
        """Dự đoán xác suất phiên tiếp theo dựa trên chuỗi lịch sử gần nhất"""
        if not self.is_trained or len(history_data) < lookback:
            return None, 50
            
        last_window = history_data[-lookback:]
        feature_vector = []
        for h in last_window:
            res_code = 1 if h["ket_qua"] == "Tài" else 0
            feature_vector.extend([res_code, h["tong"]] + h["xuc_xac"])
            
        X_pred = np.array([feature_vector])
        try:
            proba = self.model.predict_proba(X_pred)[0]
            xiu_prob, tai_prob = proba[0], proba[1]
            
            if tai_prob > xiu_prob:
                return "Tài", round(tai_prob * 100, 1)
            else:
                return "Xỉu", round(xiu_prob * 100, 1)
        except:
            return None, 50

# Khởi tạo thực thể Bộ não Deep Learning độc lập
deep_brain = NeuralNetworkAgent()

# =========================================
# ⚙️ CÁC THUẬT TOÁN NỀN TẢNG (Gốc của bạn)
# =========================================
def anti_stubborn_ai():
    if len(predict_history) < 4: return None
    last_preds = [p["predict"] for p in predict_history[-4:] if "Bỏ qua" not in p["predict"]]
    if len(last_preds) >= 3 and len(set(last_preds[-3:])) == 1:
        return "Xỉu" if last_preds[-1] == "Tài" else "Tài"
    return None

def trend_dynamic_ai():
    if len(history) < 10: return None
    recent = history[-10:]
    tai_score, xiu_score = 0, 0
    for index, item in enumerate(recent):
        weight = (index + 1) * 0.2 
        if item["ket_qua"] == "Tài": tai_score += weight
        else: xiu_score += weight
    if tai_score > xiu_score: return "Tài"
    elif xiu_score > tai_score: return "Xỉu"
    return None

def pattern_ai():
    if len(history) < 30: return None
    votes = []
    for size in range(3, 8):
        current = [x["ket_qua"] for x in history[-size:]]
        for i in range(len(history) - size - 1):
            if [x["ket_qua"] for x in history[i:i+size]] == current:
                votes.append(history[i + size]["ket_qua"])
    if not votes: return None
    return Counter(votes).most_common(1)[0][0]

def markov_ai():
    if len(history) < 20: return None
    states = ["TàiTài", "TàiXỉu", "XỉuTài", "XỉuXỉu"]
    transitions = {s: {"Tài": 0, "Xỉu": 0} for s in states}
    
    scan_zone = history[-30:]
    for i in range(len(scan_zone) - 2):
        state = scan_zone[i]["ket_qua"] + scan_zone[i+1]["ket_qua"]
        nxt = scan_zone[i+2]["ket_qua"]
        if state in transitions: 
            transitions[state][nxt] += 1
            
    current_state = history[-2]["ket_qua"] + history[-1]["ket_qua"]
    if current_state in transitions:
        tai = transitions[current_state]["Tài"]
        xiu = transitions[current_state]["Xỉu"]
        if tai > xiu: return "Tài"
        elif xiu > tai: return "Xỉu"
    return None

def streak_ai():
    if len(history) < 3: return None
    last3 = [x["ket_qua"] for x in history[-3:]]
    if last3 == ["Tài"] * 3: return "Xỉu"
    elif last3 == ["Xỉu"] * 3: return "Tài"
    return None

def dice_momentum_ai():
    if not history: return None
    last_item = history[-1]
    tong = last_item.get("tong")
    xuc_xac = last_item.get("xuc_xac", [])
    if not tong or not xuc_xac: return None
    
    if len(set(xuc_xac)) == 1:
        return "Xỉu" if tong >= 11 else "Tài"
    if tong >= 16: return "Xỉu"
    if tong <= 5: return "Tài"
    return None

def hidden_cycle_ai():
    if len(history) < 40: return None
    recent = [x["ket_qua"] for x in history[-25:]]
    best_cycle, best_score = None, 0
    for cycle in range(2, 8):
        score = sum(1 for i in range(len(recent) - cycle) if recent[i] == recent[i+cycle])
        if score > best_score: 
            best_score, best_cycle = score, cycle
    if best_cycle and best_score >= 5:
        return recent[len(recent) % best_cycle]
    return None

def bayes_short_ai():
    if len(history) < 15: return None
    recent = [x["ket_qua"] for x in history[-15:]]
    tai, xiu = recent.count("Tài"), recent.count("Xỉu")
    return "Xỉu" if tai > xiu else "Tài"

# =========================================
# ĐIỀU CHỈNH TRỌNG SỐ TÍCH LŨY DỘNG
# =========================================
def update_weights_dynamic():
    global ai_weights
    if not predict_history: return
    
    last_pred = predict_history[-1]
    actual = last_pred.get("actual")
    if not actual: return

    for ai_name, vote in last_pred.get("ai_votes", {}).items():
        ai_key = ai_name.lower().split()[0] # Tránh dính ký tự phần trăm của DEEP_LEARNING
        if ai_key in ai_weights:
            if vote == actual:
                ai_weights[ai_key] = min(3.0, ai_weights[ai_key] + 0.2)
            else:
                ai_weights[ai_key] = max(0.1, ai_weights[ai_key] - 0.2)

# =========================================
# NÂNG CẤP: ENSEMBLE ENGINE V4
# =========================================
def super_ai():
    votes = {"Tài": 0, "Xỉu": 0}
    ai_votes = {}

    funcs = {
        "ANTI_STUBBORN": anti_stubborn_ai, "PATTERN": pattern_ai, 
        "MARKOV": markov_ai, "TREND_DYNAMIC": trend_dynamic_ai,
        "STREAK": streak_ai, "DICE_MOMENTUM": dice_momentum_ai, 
        "CYCLE": hidden_cycle_ai, "BAYES_SHORT": bayes_short_ai
    }
    
    base_scores = {
        "ANTI_STUBBORN": 6, "PATTERN": 4, "MARKOV": 4, 
        "TREND_DYNAMIC": 5, "STREAK": 4, "DICE_MOMENTUM": 5, 
        "CYCLE": 3, "BAYES_SHORT": 3
    }

    # 1. Thu thập phiếu bầu từ các thuật toán cũ
    for name, func in funcs.items():
        res = func()
        if res:
            votes[res] += base_scores[name] * ai_weights.get(name.lower(), 1.0)
            ai_votes[name] = res

    # 2. Huấn luyện trực tuyến & Lấy dự đoán từ Bộ Não Mạng Nơ-ron Deep Learning
    deep_brain.train_online(history)
    deep_res, deep_conf = deep_brain.predict_next(history)
    
    if deep_res:
        # Trọng số điểm cơ bản cao (6 điểm) nhân thêm hệ số mức độ tự tin thực tế của mạng nơ-ron
        deep_score = 6 * (deep_conf / 100.0)
        votes[deep_res] += deep_score
        ai_votes[f"DEEP_LEARNING_NET ({deep_conf}%)"] = deep_res

    # 3. Tổng hợp kết quả phiếu bầu cuối cùng
    if votes["Tài"] > votes["Xỉu"]: final = "Tài"
    elif votes["Xỉu"] > votes["Tài"]: final = "Xỉu"
    else: return "Bỏ qua (Cân bằng điểm) ⏸️", 50, ai_votes

    total_score = votes["Tài"] + votes["Xỉu"]
    confidence = round((votes[final] / total_score) * 100, 1) if total_score > 0 else 50
    
    # NÂNG CẤP: Bộ lọc an toàn tăng từ 58% lên 62% nhằm tránh nhiễu khi thị trường đổi thuật toán liên tục
    if confidence < 62:
        return f"Bỏ qua (Độ đồng thuận {confidence}% thấp) ⏸️", confidence, ai_votes

    return final, max(35, min(confidence, 99)), ai_votes

def accuracy():
    checked = [x for x in predict_history if x.get("correct") is not None]
    if not checked: return 0
    return round((sum(1 for x in checked if x["correct"]) / len(checked)) * 100, 1)

def build_message(target_phien):
    predict, confidence, ai_votes = super_ai()
    acc = accuracy()
    detail = "".join([f"\n• {k} → {v}" for k, v in ai_votes.items()])
    action_icon = "🔥 VÀO TIỀN" if "Bỏ qua" not in predict else "⚠️ CHỜ KHUNG CẦU"
    
    msg = f"""
🔮 <b>SUPER AI ENGINE V4 (DEEP LEARNING)</b>

🎯 <b>Phiên dự đoán:</b> {target_phien}
🤖 <b>Trạng thái AI:</b> <b>{predict}</b>
⚡ <b>Khuyến nghị:</b> {action_icon}
📊 <b>Tỷ lệ đồng thuận:</b> {confidence}%
📈 <b>Accuracy hệ thống:</b> {acc}%

━━━━━━━━━━
🧠 <b>BẢN ĐỒ PHIẾU BẦU CỦA CÁC AI</b>{detail}
"""
    return msg, predict, ai_votes

# =========================================
# VÒNG LẶP CORE HỆ THỐNG
# =========================================
def run_bot():
    global last_phien, history, predict_history, ai_weights
    log("🚀 SUPER AI BOT V4 (DEEP LEARNING NET) STARTED")
    send_telegram("✅ SUPER AI BOT V4 CONNECTED - ĐÃ TÍCH HỢP MẠNG NƠ-RON TỰ HỌC")

    if os.path.exists(MODEL_FILE):
        try:
            with open(MODEL_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                history = data.get("history", [])
                predict_history = data.get("predict_history", [])
                ai_weights = data.get("ai_weights", ai_weights)
                log(f"🧠 Loaded {len(history)} phiên lịch sử từ file.")
        except Exception as e:
            log(f"⚠️ Không thể đọc file model cũ: {e}")

    while True:
        try:
            response = requests.get(API_URL, timeout=4)
            if response.status_code != 200:
                time.sleep(2); continue
                
            data = response.json()
            current = data.get("current")
            if not current:
                time.sleep(2); continue

            phien_api = int(current.get("phien"))
            ket_qua_api = str(current.get("ket_qua"))
            tong_api = int(current.get("tong"))
            xuc_xac_api = list(map(int, current.get("xuc_xac", [])))

            if last_phien is not None and phien_api != last_phien:
                
                # 1. Đối chiếu kết quả thực tế cho phiên vừa đóng
                if predict_history:
                    for pred in reversed(predict_history):
                        if int(pred["phien"]) == phien_api and "actual" not in pred:
                            pred["actual"] = ket_qua_api
                            if "Bỏ qua" in pred["predict"]:
                                pred["correct"] = None
                            else:
                                pred["correct"] = (pred["predict"] == ket_qua_api)
                            
                            update_weights_dynamic()
                            break

                # 2. Nạp dữ liệu mới vào bộ nhớ lịch sử
                history.append({"phien": phien_api, "ket_qua": ket_qua_api, "tong": tong_api, "xuc_xac": xuc_xac_api})
                if len(history) > 1200: history.pop(0) # Tăng giới hạn bộ nhớ học lên 1200 phiên

                # 3. Tạo dự đoán cho phiên kế tiếp (Target = phien_api + 1)
                target_phien = phien_api + 1
                message, predict, ai_votes = build_message(target_phien)

                predict_history.append({"phien": target_phien, "predict": predict, "ai_votes": ai_votes})
                if len(predict_history) > 1000: predict_history.pop(0)

                # 4. Lưu mô hình xuống ổ cứng bền vững
                with open(MODEL_FILE, "w", encoding="utf-8") as f:
                    json.dump({"history": history, "predict_history": predict_history, "ai_weights": ai_weights}, f, indent=4)
                
                send_telegram(message)
                last_phien = phien_api

            elif last_phien is None:
                last_phien = phien_api
                if not history or history[-1]["phien"] != phien_api:
                    history.append({"phien": phien_api, "ket_qua": ket_qua_api, "tong": tong_api, "xuc_xac": xuc_xac_api})
                
                log(f"📡 Khởi tạo thành công tại phiên: {phien_api}")
                target_phien = phien_api + 1
                message, predict, ai_votes = build_message(target_phien)
                predict_history.append({"phien": target_phien, "predict": predict, "ai_votes": ai_votes})
                send_telegram(message)

        except Exception as e:
            log(f"❌ Vòng lặp chính lỗi: {e}")
        time.sleep(2) 

if __name__ == "__main__":
    run_bot()
