# bot.py (텔레그램 알림 모듈)

import os
import time
import logging
import requests
from dotenv import load_dotenv

# .env 파일에서 환경 변수 로드
load_dotenv()

# 환경 변수에서 텔레그램 정보 가져오기
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
API_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

def send_telegram_alert(title: str, message_body: str) -> bool:
    """
    지정된 제목과 내용으로 텔레그램 알림을 전송합니다.
    성공 시 True, 실패 시 False를 반환합니다.
    """
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        logging.error("텔레그램 설정 오류: TELEGRAM_TOKEN 또는 TELEGRAM_CHAT_ID가 .env 파일에 설정되지 않았습니다.")
        return False

    # 현재 시간을 메시지에 추가
    current_time = time.strftime('%Y-%m-%d %H:%M:%S')

    # 최종 메시지 조합 (HTML 형식)
    full_message = (
        f"{title}\n\n"
        f"{message_body}\n\n"
        f"<sub>확인 시간: {current_time}</sub>"
    )

    # 텔레그램 API에 보낼 데이터
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": full_message,
        "parse_mode": "HTML",               # HTML 형식으로 메시지 파싱
        "disable_web_page_preview": True,   # URL 미리보기 비활성화
    }

    try:
        response = requests.post(f"{API_URL}/sendMessage", data=payload, timeout=10)
        response.raise_for_status()  # HTTP 오류 발생 시 예외 발생
        logging.info("✅ 텔레그램 메시지가 성공적으로 전송되었습니다.")
        return True
    except requests.exceptions.RequestException as e:
        logging.error(f"❌ 텔레그램 메시지 전송 중 오류 발생: {e}")
        return False
    except Exception as e:
        logging.error(f"❌ 텔레그램 메시지 전송 중 예기치 않은 오류 발생: {e}")
        return False

if __name__ == '__main__':
    # bot.py 단독 실행 시 테스트용 코드
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logging.info("bot.py 단독 테스트 시작")

    if TELEGRAM_TOKEN and TELEGRAM_CHAT_ID:
        test_title = "✈️ 대한항공 마일리지 좌석 발견! (테스트) ✈️"
        test_body = (
            "<b>테스트: 뉴욕 프레스티지석</b>\n\n"
            "<b>노선:</b> ICN ↔️ JFK\n"
            "<b>날짜:</b> 2025-12-25\n"
            "<b>좌석:</b> Prestige\n\n"
            "<a href='https://www.koreanair.com'>대한항공 웹사이트로 바로가기</a>"
        )
        send_telegram_alert(test_title, test_body)
    else:
        logging.warning("TELEGRAM_TOKEN 또는 TELEGRAM_CHAT_ID가 .env에 설정되지 않아 테스트를 건너뜁니다.")

    logging.info("bot.py 단독 테스트 종료")
