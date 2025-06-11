# korean_air_checker.py (대한항공 마일리지 좌석 확인 메인 스크립트)

import os
import time
import yaml
import logging
import random
from datetime import datetime

from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException

# webdriver-manager 임포트 (SSL 설정과 관련)
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service

# 텔레그램 알림 함수 임포트
from bot import send_telegram_alert

# --- 기본 설정 ---
# .env 파일 로드
load_dotenv()

# 로깅 설정
LOG_FILE_NAME = "korean_air_checker.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE_NAME, encoding='utf-8', mode='a'),
        logging.StreamHandler()
    ]
)

# --- 헬퍼 함수 ---
def init_driver(use_uc=True):
    """
    봇 탐지를 우회하기 위한 설정이 적용된 웹 드라이버를 초기화합니다.
    (SSL 인증서 검증 비활성화 코드 추가)
    """
    logging.info(f"웹 드라이버 초기화 시작 (undetected-chromedriver 사용: {use_uc})")
    
    # --- SSL 인증서 검증 비활성화 시작 ---
    # 특정 네트워크 환경(회사 등)에서 webdriver-manager가 드라이버를 다운로드할 때
    # 발생하는 SSL 오류를 방지하기 위해 일시적으로 검증을 비활성화합니다.
    original_ssl_verify = os.environ.get('WDM_SSL_VERIFY')
    os.environ['WDM_SSL_VERIFY'] = '0'
    logging.info("드라이버 다운로드를 위해 일시적으로 SSL 인증서 검증을 비활성화합니다.")
    # --- SSL 인증서 검증 비활성화 끝 ---

    driver = None
    try:
        if use_uc:
            import undetected_chromedriver as uc
            options = uc.ChromeOptions()
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument("--disable-blink-features=AutomationControlled")
            driver = uc.Chrome(options=options)
            logging.info("undetected-chromedriver를 사용하여 드라이버를 초기화했습니다.")
        else:
            options = webdriver.ChromeOptions()
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=options)
            logging.info("일반 Selenium WebDriver 초기화 성공!")
        
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        return driver
        
    except Exception as e:
        logging.error(f"드라이버 초기화 중 오류 발생: {e}", exc_info=True)
        if driver:
            driver.quit()
        raise
        
    finally:
        # --- SSL 인증서 설정 복원 ---
        # 드라이버 초기화가 성공하든 실패하든, 원래의 SSL 설정을 복원합니다.
        if original_ssl_verify is None:
            if 'WDM_SSL_VERIFY' in os.environ:
                del os.environ['WDM_SSL_VERIFY']
                logging.info("SSL 인증서 검증 설정을 원래대로 복원했습니다 (기본값).")
        else:
            os.environ['WDM_SSL_VERIFY'] = original_ssl_verify
            logging.info(f"SSL 인증서 검증 설정을 원래 값('{original_ssl_verify}')으로 복원했습니다.")
        # --- SSL 인증서 설정 복원 끝 ---

def random_delay(min_seconds=2, max_seconds=5):
    """지정된 범위 내에서 랜덤한 시간 동안 실행을 지연시킵니다."""
    delay = random.uniform(min_seconds, max_seconds)
    logging.debug(f"랜덤 지연: {delay:.2f}초")
    time.sleep(delay)

def do_korean_air_login(driver, user_id, password):
    """
    대한항공 웹사이트에 로그인합니다.
    ⚠️ 웹사이트 구조 변경 시 가장 먼저 실패할 수 있는 부분입니다.
    """
    logging.info("대한항공 로그인을 시도합니다.")
    login_url = "https://www.koreanair.com/kr/ko/booking/login"
    try:
        driver.get(login_url)
        wait = WebDriverWait(driver, 20)

        # 아이디 입력
        # ⚠️ 선택자 예시: ID가 'userID'인 input 요소를 찾습니다.
        id_input = wait.until(EC.visibility_of_element_located((By.ID, "userID")))
        id_input.send_keys(user_id)
        logging.info("아이디 입력 완료.")
        random_delay(0.5, 1.5)

        # 비밀번호 입력
        # ⚠️ 선택자 예시: ID가 'userPW'인 input 요소를 찾습니다.
        pw_input = driver.find_element(By.ID, "userPW")
        pw_input.send_keys(password)
        logging.info("비밀번호 입력 완료.")
        random_delay(0.5, 1.5)

        # 로그인 버튼 클릭
        # ⚠️ 선택자 예시: id가 'btn-login'인 버튼을 찾습니다.
        login_button = driver.find_element(By.ID, "btn-login")
        login_button.click()

        # 로그인 성공 확인 (예: 로그아웃 버튼이 보일 때까지 대기)
        # ⚠️ 선택자 예시: '로그아웃' 텍스트를 포함하는 링크를 찾습니다.
        wait.until(EC.presence_of_element_located((By.PARTIAL_LINK_TEXT, "로그아웃")))
        logging.info("✅ 로그인 성공 확인.")
        return True

    except TimeoutException:
        logging.error("로그인 과정 중 타임아웃 발생. 로그인 페이지 구조가 변경되었을 수 있습니다.")
        driver.save_screenshot("debug_login_timeout.png")
        return False
    except Exception as e:
        logging.error(f"로그인 중 예기치 않은 오류 발생: {e}")
        driver.save_screenshot("debug_login_error.png")
        return False

def check_seat_availability(driver, search_info):
    """
    설정된 정보에 따라 마일리지 좌석을 검색하고 결과를 반환합니다.
    ⚠️ 웹사이트 구조 변경 시 가장 많이 수정해야 할 부분입니다.
    """
    desc = search_info['description']
    origin = search_info['origin']
    dest = search_info['destination']
    dep_date = search_info['departure_date']
    cabin = search_info['cabin_class']
    
    logging.info(f"--- '{desc}' 검색 시작: {origin}->{dest} ({dep_date}), {cabin} ---")
    
    try:
        # 항공권 예매 메인 페이지로 이동
        driver.get("https://www.koreanair.com/kr/ko")
        wait = WebDriverWait(driver, 20)
        
        # '마일로 예매' 탭 선택
        # ⚠️ 선택자 예시: id가 'tab-2-2'인 요소를 찾습니다.
        miles_booking_tab = wait.until(EC.element_to_be_clickable((By.ID, "tab-2-2")))
        miles_booking_tab.click()
        logging.info("'마일로 예매' 탭 선택.")
        random_delay()

        # 출발지 입력
        # ⚠️ 선택자 예시: id가 'from_city'인 input 요소를 찾습니다.
        origin_input = driver.find_element(By.ID, "from_city")
        origin_input.clear()
        origin_input.send_keys(origin)
        time.sleep(1)
        origin_input.send_keys(Keys.RETURN)
        logging.info(f"출발지 입력: {origin}")
        
        # 도착지 입력
        # ⚠️ 선택자 예시: id가 'to_city'인 input 요소를 찾습니다.
        dest_input = driver.find_element(By.ID, "to_city")
        dest_input.clear()
        dest_input.send_keys(dest)
        time.sleep(1)
        dest_input.send_keys(Keys.RETURN)
        logging.info(f"도착지 입력: {dest}")

        # 날짜 입력 (날짜 입력은 웹사이트마다 방식이 매우 다릅니다)
        # 여기서는 날짜 입력 필드를 직접 수정하는 방식을 가정합니다.
        # ⚠️ 선택자 예시: id가 'sdate'인 input 요소를 찾습니다.
        date_input = driver.find_element(By.ID, "sdate")
        driver.execute_script("arguments[0].value = arguments[1];", date_input, dep_date)
        logging.info(f"날짜 입력: {dep_date}")
        random_delay()

        # 항공권 검색 버튼 클릭
        # ⚠️ 선택자 예시: class 이름에 'btn-search'가 포함된 버튼을 찾습니다.
        search_button = driver.find_element(By.CLASS_NAME, "btn-search")
        search_button.click()
        logging.info("항공권 검색 버튼 클릭.")

        # --- 결과 분석 ---
        # 결과 페이지 로드를 기다립니다. (결과 페이지의 특정 요소가 나타날 때까지)
        # ⚠️ 선택자 예시: id가 'flight-result-list'인 컨테이너를 기다립니다.
        wait.until(EC.presence_of_element_located((By.ID, "flight-result-list")))
        logging.info("결과 페이지 로드 완료.")
        random_delay(3, 6)

        # 좌석 등급에 따라 예약 가능 여부 확인
        # ⚠️ 선택자 예시: 각 좌석 등급(economy, prestige, first) 섹션에서
        # '예약 가능' 또는 '좌석 선택' 같은 버튼이 활성화되어 있는지 확인합니다.
        # 이 선택자는 매우 유동적이므로 반드시 실제 페이지를 보고 수정해야 합니다.
        
        cabin_selector_map = {
            'economy': f"//div[@data-class='economy']//button[not(@disabled)]",
            'prestige': f"//div[@data-class='prestige']//button[not(@disabled)]",
            'first': f"//div[@data-class='first']//button[not(@disabled)]"
        }
        
        xpath_selector = cabin_selector_map.get(cabin)
        if not xpath_selector:
            logging.error(f"잘못된 좌석 등급: {cabin}")
            return False

        try:
            # 비활성화되지 않은(not(@disabled)) 예약 버튼이 있는지 확인
            available_seat_element = driver.find_element(By.XPATH, xpath_selector)
            if available_seat_element.is_displayed():
                logging.info(f"✅ 좌석 발견! [{desc}]")
                return True
            else:
                logging.info(f"❌ 좌석 없음 (요소는 있으나 보이지 않음). [{desc}]")
                return False
        except NoSuchElementException:
            logging.info(f"❌ 좌석 없음 (해당 요소 없음). [{desc}]")
            return False

    except TimeoutException:
        logging.warning(f"'{desc}' 검색 중 타임아웃 발생. 페이지 구조 변경 또는 네트워크 문제일 수 있습니다.")
        driver.save_screenshot(f"debug_search_timeout_{origin}_{dest}.png")
        return False
    except Exception as e:
        logging.error(f"'{desc}' 검색 중 예기치 않은 오류 발생: {e}")
        driver.save_screenshot(f"debug_search_error_{origin}_{dest}.png")
        return False


# --- 메인 실행 로직 ---
def main():
    """스크립트의 메인 실행 함수입니다."""
    logging.info("=======================================================")
    logging.info("  대한항공 마일리지 좌석 확인 스크립트 시작")
    logging.info("=======================================================")
    
    # 설정 파일 로드
    try:
        with open("korean_air_config.yaml", 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        global_settings = config.get('global_settings', {})
        searches = config.get('searches', [])
        if not searches:
            logging.warning("korean_air_config.yaml에 검색할 항목이 없습니다. 스크립트를 종료합니다.")
            return
    except FileNotFoundError:
        logging.critical("korean_air_config.yaml 파일을 찾을 수 없습니다. 스크립트를 종료합니다.")
        return
    except Exception as e:
        logging.critical(f"설정 파일 로드 중 오류 발생: {e}")
        return

    # 환경 변수에서 로그인 정보 가져오기
    USER_ID = os.getenv("KOREAN_AIR_ID")
    USER_PASSWORD = os.getenv("KOREAN_AIR_PASSWORD")
    if not USER_ID or not USER_PASSWORD:
        logging.critical("KOREAN_AIR_ID 또는 KOREAN_AIR_PASSWORD 환경 변수가 설정되지 않았습니다.")
        return

    driver = None
    try:
        # 웹 드라이버 초기화
        use_uc = global_settings.get('use_undetected_chromedriver', True)
        driver = init_driver(use_uc=use_uc)
        
        # 로그인
        if not do_korean_air_login(driver, USER_ID, USER_PASSWORD):
            logging.critical("로그인에 실패하여 스크립트를 종료합니다.")
            return
        
        # 메인 루프 시작
        while True:
            # 설정된 항공편 목록 순회
            for i, search_item in enumerate(searches):
                if not search_item.get('enabled', True):
                    logging.info(f"'{search_item.get('description')}' 항목은 비활성화되어 건너뜁니다.")
                    continue
                
                is_available = check_seat_availability(driver, search_item)
                
                if is_available:
                    # 좌석이 있고, 이전에 알림을 보낸 적이 없다면 알림 전송
                    # (간단한 중복 방지를 위해 last_notified 필드 활용 가능)
                    logging.info(f"'{search_item['description']}'에 대한 알림을 전송합니다.")
                    
                    title = "✈️ 대한항공 마일리지 좌석 발견! ✈️"
                    message_body = (
                        f"<b>{search_item['description']}</b>\n\n"
                        f"<b>노선:</b> {search_item['origin']} ↔️ {search_item['destination']}\n"
                        f"<b>날짜:</b> {search_item['departure_date']}\n"
                        f"<b>좌석:</b> {search_item['cabin_class'].capitalize()}\n\n"
                        f"지금 바로 확인해보세요!\n"
                        f"<a href='https://www.koreanair.com'>대한항공 웹사이트로 바로가기</a>"
                    )
                    
                    # 텔레그램 알림 전송
                    send_telegram_alert(title, message_body)
                    
                    # 알림을 보낸 후, 이 항목을 비활성화하여 중복 알림 방지
                    # 또는 last_notified 필드를 업데이트하여 일정 시간 동안 알리지 않도록 로직 추가 가능
                    search_item['enabled'] = False 
                    
                # 다음 검색 전 랜덤 딜레이
                delay_range = global_settings.get('delay_between_searches_seconds', [15, 30])
                random_delay(delay_range[0], delay_range[1])
            
            # 설정 파일에 변경 사항(예: enabled: false) 저장
            try:
                with open("korean_air_config.yaml", 'w', encoding='utf-8') as f:
                    yaml.dump(config, f, allow_unicode=True, sort_keys=False)
                logging.info("설정 파일에 변경 사항을 저장했습니다.")
            except Exception as e:
                logging.error(f"설정 파일 저장 중 오류 발생: {e}")

            # 다음 전체 실행 주기까지 대기
            run_interval_minutes = global_settings.get('run_interval_minutes', 60)
            logging.info(f"모든 항목 확인 완료. {run_interval_minutes}분 후 다시 시작합니다.")
            time.sleep(run_interval_minutes * 60)

    except KeyboardInterrupt:
        logging.info("사용자에 의해 스크립트가 중단되었습니다.")
    except Exception as e:
        logging.critical(f"메인 로직 실행 중 심각한 오류 발생: {e}", exc_info=True)
        if driver:
            driver.save_screenshot("debug_critical_error.png")
    finally:
        if driver:
            driver.quit()
        logging.info("=======================================================")
        logging.info("  스크립트 실행 종료")
        logging.info("=======================================================")


if __name__ == "__main__":
    main()
