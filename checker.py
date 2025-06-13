# korean_air_checker_playwright.py (대한항공 마일리지 좌석 예약 가능 체커 - Playwright Stealth 완전 동작 버전)

import os
import time
import yaml
import logging
import pickle
import random
import ssl
import urllib3
from datetime import datetime

# Playwright 관련 라이브러리
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# 기타 유용한 라이브러리
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

# 텔레그램 알림 함수 임포트
try:
    from bot import send_telegram_alert
except ImportError:
    def send_telegram_alert(title, message):
        logging.warning("bot.py를 찾을 수 없어 텔레그램 알림을 전송할 수 없습니다.")
        print(f"\n--- 알림 내용 ---\n제목: {title}\n내용: {message}\n-----------------")

# 1. 전역 설정
load_dotenv()
ssl._create_default_https_context = ssl._create_unverified_context
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
os.environ['WDM_SSL_VERIFY'] = '0'

LOG_FILE_NAME = "korean_air_checker_playwright.log"
COOKIE_FILE = "korean_air_cookies_playwright.pkl"
CONFIG_FILE = "korean_air_config.yaml"
BASE_URL = "https://www.koreanair.com"
DEFAULT_TIMEOUT = 10
RETRY_ATTEMPTS = 2

# Playwright 전역 객체
_playwright_objects = None

# Selenium 호환 예외 클래스들
class TimeoutException(Exception):
    pass

class NoSuchElementException(Exception):
    pass

class WebDriverException(Exception):
    pass

class ElementClickInterceptedException(Exception):
    pass

# 2. 로깅 설정
def setup_logging():
    """스크립트의 로깅 시스템을 설정합니다."""
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - [%(funcName)s:%(lineno)d] - %(message)s',
        handlers=[
            logging.FileHandler(LOG_FILE_NAME, encoding='utf-8', mode='a'),
            logging.StreamHandler()
        ]
    )
    logging.getLogger("playwright").setLevel(logging.WARNING)

# 3. 헬퍼 함수
def random_delay(min_seconds=1.5, max_seconds=3.0):
    """지정된 범위 내에서 랜덤한 시간 동안 실행을 지연시킵니다."""
    time.sleep(random.uniform(min_seconds, max_seconds))

def expand_shadow_element(driver, element):
    """섀도우 DOM을 확장하여 내부 요소에 접근 가능하게 합니다."""
    try:
        if hasattr(element, 'locator'):
            # Playwright Locator의 경우
            shadow_root = element.locator.evaluate_handle("element => element.shadowRoot")
        else:
            # ElementHandle의 경우
            shadow_root = element.evaluate_handle("element => element.shadowRoot")
        
        return MockShadowRoot(shadow_root, driver.page)
    except Exception as e:
        logging.error(f"섀도우 DOM 접근 실패: {e}")
        return None

class MockShadowRoot:
    """섀도우 DOM root를 위한 Mock 객체"""
    def __init__(self, js_handle, page):
        self.js_handle = js_handle
        self.page = page
    
    def wait_for_selector(self, selector, timeout=5000):
        """섀도우 DOM 내에서 요소 대기"""
        try:
            # JSHandle을 통해 직접 쿼리
            return self.js_handle.evaluate_handle(f"""
                (shadowRoot) => {{
                    const element = shadowRoot.querySelector('{selector}');
                    if (!element) throw new Error('Element not found');
                    return element;
                }}
            """)
        except Exception as e:
            # 대기 시간 동안 재시도
            start_time = time.time()
            while time.time() - start_time < timeout / 1000:
                try:
                    return self.js_handle.evaluate_handle(f"""
                        (shadowRoot) => {{
                            const element = shadowRoot.querySelector('{selector}');
                            if (!element) throw new Error('Element not found');
                            return element;
                        }}
                    """)
                except:
                    time.sleep(0.1)
            raise PlaywrightTimeoutError(f"Element {selector} not found in shadow DOM")

def init_driver():
    """웹 드라이버를 초기화합니다."""
    global _playwright_objects
    logging.info("웹 드라이버 초기화를 시작합니다.")
    
    playwright = sync_playwright().start()
    
    # --- 수정된 부분 ---
    # Playwright의 자체 브라우저 대신, 컴퓨터에 이미 설치된 Chrome을 사용하도록 변경
    try:
        logging.info("컴퓨터에 설치된 Chrome 브라우저를 사용합니다 (channel='chrome').")
        browser = playwright.chromium.launch(
            channel="chrome",  # 이 부분이 핵심입니다.
            headless=False,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--window-size=1920,1080",
                "--disable-blink-features=AutomationControlled",
                "--disable-web-security",
                "--disable-features=VizDisplayCompositor"
            ]
        )
    except Exception as e:
        logging.warning(f"Chrome (channel='chrome') 실행 실패: {e}")
        logging.info("컴퓨터에 설치된 Edge 브라우저로 재시도합니다 (channel='msedge').")
        # Chrome이 없거나 오류 발생 시 Edge로 재시도
        browser = playwright.chromium.launch(
            channel="msedge", # Edge를 사용하도록 설정
            headless=False,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--window-size=1920,1080",
                "--disable-blink-features=AutomationControlled",
                "--disable-web-security",
                "--disable-features=VizDisplayCompositor"
            ]
        )
    # --- 수정 끝 ---
    
    # 최신 Chrome 헤더로 컨텍스트 생성
    context = browser.new_context(
        viewport={'width': 1920, 'height': 1080},
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        locale='ko-KR',
        timezone_id='Asia/Seoul',
        extra_http_headers={
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ko-KR,ko;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1'
        }
    )
    
    page = context.new_page()
    
    # 최신 playwright-stealth 설치 확인
    try:
        from playwright_stealth import stealth_sync
        stealth_sync(page)
        stealth_applied = True
        logging.info("✅ playwright-stealth 적용 완료")
    except ImportError:
        logging.warning("⚠️  playwright-stealth가 설치되지 않음. 설치 명령: pip install playwright-stealth")
        stealth_applied = False
    except Exception as e:
        logging.warning(f"⚠️  playwright-stealth 적용 실패: {e}")
        stealth_applied = False
    
    # 추가 봇 탐지 우회 스크립트
    page.add_init_script("""
        // 기본 webdriver 속성 제거
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined,
        });
        
        // Chrome 객체 추가
        window.chrome = {
            runtime: {},
            loadTimes: function() {},
            csi: function() {},
            app: {}
        };
        
        // Permissions API 우회
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
        );
        
        // Plugin array 수정
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5],
        });
        
        // Languages 설정
        Object.defineProperty(navigator, 'languages', {
            get: () => ['ko-KR', 'ko', 'en-US', 'en'],
        });
    """)
    
    # 타임아웃 설정
    context.set_default_timeout(40000)
    
    # 전역 객체에 저장
    _playwright_objects = {
        'playwright': playwright,
        'browser': browser, 
        'context': context,
        'page': page,
        'stealth_applied': stealth_applied
    }
    
    logging.info("웹 드라이버 초기화 완료")
    if stealth_applied:
        logging.info("🥷 스텔스 모드 활성화됨")
    
    return MockDriver(_playwright_objects)

class MockDriver:
    """기존 Selenium driver와 호환되는 Mock 객체"""
    def __init__(self, pw_objects):
        self.pw_objects = pw_objects
        self.page = pw_objects['page']
        self.context = pw_objects['context']
    
    def get(self, url):
        """기존 driver.get()과 동일"""
        self.page.goto(url, wait_until='networkidle', timeout=60000)
    
    def refresh(self):
        """기존 driver.refresh()와 동일"""
        self.page.reload(wait_until='networkidle')
    
    def quit(self):
        """기존 driver.quit()과 동일"""
        try:
            self.pw_objects['browser'].close()
            self.pw_objects['playwright'].stop()
        except Exception as e:
            logging.warning(f"브라우저 종료 중 오류: {e}")
    
    def get_cookies(self):
        """기존 driver.get_cookies()와 동일"""
        return self.context.cookies()
    
    def add_cookie(self, cookie):
        """기존 driver.add_cookie()와 동일"""
        try:
            if isinstance(cookie, dict):
                self.context.add_cookies([cookie])
        except Exception as e:
            logging.debug(f"쿠키 추가 실패 (무시됨): {e}")
    
    def execute_script(self, script, *args):
        """기존 driver.execute_script()와 동일"""
        if args:
            element = args[0]
            if hasattr(element, 'locator'):
                # MockElement인 경우
                return element.locator.evaluate(script)
            else:
                # 다른 객체인 경우
                return self.page.evaluate(script)
        else:
            return self.page.evaluate(script)
    
    def save_screenshot(self, filename):
        """기존 driver.save_screenshot()와 동일"""
        self.page.screenshot(path=filename, full_page=True)
    
    @property
    def current_url(self):
        """기존 driver.current_url과 동일"""
        return self.page.url
    
    @property
    def title(self):
        """기존 driver.title과 동일"""
        return self.page.title()
    
    def find_element(self, by, value):
        """기존 driver.find_element()와 유사"""
        try:
            if by == "css selector" or by == "CSS_SELECTOR":
                return MockElement(self.page.locator(value))
            elif by == "xpath" or by == "XPATH":
                return MockElement(self.page.locator(f"xpath={value}"))
            elif by == "id" or by == "ID":
                return MockElement(self.page.locator(f"#{value}"))
            elif by == "tag name" or by == "TAG_NAME":
                return MockElement(self.page.locator(value))
            else:
                return MockElement(self.page.locator(value))
        except Exception as e:
            raise NoSuchElementException(f"Element not found: {value}")
    
    def find_elements(self, by, value):
        """기존 driver.find_elements()와 유사"""
        try:
            if by == "css selector" or by == "CSS_SELECTOR":
                locator = self.page.locator(value)
            elif by == "xpath" or by == "XPATH":
                locator = self.page.locator(f"xpath={value}")
            elif by == "id" or by == "ID":
                locator = self.page.locator(f"#{value}")
            elif by == "tag name" or by == "TAG_NAME":
                locator = self.page.locator(value)
            else:
                locator = self.page.locator(value)
            
            # 요소 존재 확인 후 count 호출
            try:
                # 짧은 시간 대기로 요소 존재 확인
                locator.first.wait_for(timeout=1000)
                count = locator.count()
                return [MockElement(locator.nth(i)) for i in range(count)]
            except PlaywrightTimeoutError:
                return []
        except Exception:
            return []

class MockElement:
    """기존 Selenium WebElement와 호환되는 Mock 객체"""
    def __init__(self, locator):
        self.locator = locator
    
    def click(self):
        """기존 element.click()과 동일"""
        self.locator.click()
    
    def send_keys(self, text):
        """기존 element.send_keys()와 완전히 동일한 동작"""
        if text == '\n':
            self.locator.press('Enter')
        elif text == '\b':
            self.locator.press('Backspace')
        else:
            # Playwright에서 안전하게 현재 값 가져오기
            try:
                # input 요소인지 확인
                tag_name = self.locator.evaluate("el => el.tagName.toLowerCase()")
                if tag_name in ['input', 'textarea']:
                    current_value = self.locator.evaluate("el => el.value || ''")
                else:
                    current_value = self.locator.evaluate("el => el.textContent || ''")
            except:
                current_value = ""
            
            # 현재 값에 새 텍스트 추가 (Selenium 방식)
            self.locator.fill(current_value + text)
    
    def clear(self):
        """기존 element.clear()와 동일"""
        self.locator.clear()
    
    def is_displayed(self):
        """기존 element.is_displayed()와 동일"""
        try:
            return self.locator.is_visible()
        except:
            return False
    
    def get_attribute(self, name):
        """기존 element.get_attribute()와 동일"""
        try:
            return self.locator.get_attribute(name)
        except:
            return None
    
    @property
    def tag_name(self):
        """기존 element.tag_name과 동일"""
        try:
            return self.locator.evaluate("el => el.tagName.toLowerCase()")
        except:
            return ""
    
    @property
    def location(self):
        """기존 element.location과 동일"""
        try:
            box = self.locator.bounding_box()
            return {'x': int(box['x']), 'y': int(box['y'])} if box else {'x': 0, 'y': 0}
        except:
            return {'x': 0, 'y': 0}
    
    @property  
    def size(self):
        """기존 element.size와 동일"""
        try:
            box = self.locator.bounding_box()
            return {'width': int(box['width']), 'height': int(box['height'])} if box else {'width': 0, 'height': 0}
        except:
            return {'width': 0, 'height': 0}
    
    def evaluate_handle(self, script):
        """섀도우 DOM용"""
        return self.locator.evaluate_handle(script)

def human_like_typing(element, text, typing_delay_range=(0.05, 0.15)):
    """사람처럼 자연스럽게 타이핑하는 함수"""
    for char in text:
        element.send_keys(char)
        time.sleep(random.uniform(*typing_delay_range))

def human_like_click(driver, element):
    """사람처럼 자연스럽게 클릭하는 함수"""
    try:
        # 요소가 화면에 보이도록 스크롤
        driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
        random_delay(0.3, 0.7)
        
        # 자연스러운 클릭
        if hasattr(element, 'locator'):
            element.locator.hover()
            time.sleep(random.uniform(0.1, 0.3))
            element.locator.click()
        else:
            element.click()
    except Exception as e:
        logging.warning(f"클릭 실패, JavaScript 클릭 시도: {e}")
        try:
            driver.execute_script("arguments[0].click();", element)
        except Exception as e2:
            logging.error(f"JavaScript 클릭도 실패: {e2}")
            raise

def find_element_with_retry(driver, by, value, condition, timeout=10, max_retries=3):
    """요소를 찾을 때까지 재시도하는 함수"""
    for attempt in range(max_retries):
        try:
            wait = WebDriverWait(driver, timeout)
            element = wait.until(condition((by, value)))
            return element
        except (TimeoutException, PlaywrightTimeoutError):
            if attempt < max_retries - 1:
                logging.debug(f"요소 찾기 재시도 {attempt + 1}/{max_retries}: {value}")
                random_delay(1, 2)
            else:
                raise
    return None

# Playwright용 WebDriverWait 및 EC 모킹
class WebDriverWait:
    def __init__(self, driver, timeout):
        self.driver = driver
        self.timeout = timeout
    
    def until(self, condition):
        """조건이 만족될 때까지 대기"""
        # condition에서 locator 정보 추출
        if hasattr(condition, 'locator_info'):
            by, selector = condition.locator_info
        elif hasattr(condition, 'args') and condition.args:
            by, selector = condition.args[0]
        else:
            raise TimeoutException("Invalid condition")
        
        # 요소 찾기
        try:
            element = self.driver.find_element(by, selector)
        except NoSuchElementException:
            raise TimeoutException(f"Element not found: {selector}")
        
        # 조건에 따라 다른 대기 방식 적용
        condition_name = getattr(condition, '__name__', '')
        try:
            if 'clickable' in condition_name:
                element.locator.wait_for(state='visible', timeout=self.timeout*1000)
                # 클릭 가능한지 추가 확인
                if not element.locator.is_enabled():
                    raise TimeoutException("Element not clickable")
            elif 'visibility' in condition_name:
                element.locator.wait_for(state='visible', timeout=self.timeout*1000)
            else:
                element.locator.wait_for(timeout=self.timeout*1000)
        except PlaywrightTimeoutError:
            raise TimeoutException(f"Timed out waiting for element: {selector}")
        
        # 조건 함수 실행
        try:
            result = condition(self.driver)
            if result:
                return result
            else:
                raise TimeoutException(f"Condition not met for element: {selector}")
        except Exception as e:
            raise TimeoutException(f"Condition execution failed: {e}")

# EC 모킹 클래스들
class EC:
    @staticmethod
    def presence_of_element_located(locator):
        def _predicate(driver):
            try:
                return driver.find_element(*locator)
            except NoSuchElementException:
                return False
        _predicate.__name__ = 'presence_of_element_located'
        _predicate.args = [locator]
        _predicate.locator_info = locator
        return _predicate
    
    @staticmethod
    def element_to_be_clickable(locator):
        def _predicate(driver):
            try:
                element = driver.find_element(*locator)
                return element if element.is_displayed() else False
            except NoSuchElementException:
                return False
        _predicate.__name__ = 'element_to_be_clickable'
        _predicate.args = [locator]
        _predicate.locator_info = locator
        return _predicate
    
    @staticmethod
    def visibility_of_element_located(locator):
        def _predicate(driver):
            try:
                element = driver.find_element(*locator)
                return element if element.is_displayed() else False
            except NoSuchElementException:
                return False
        _predicate.__name__ = 'visibility_of_element_located'
        _predicate.args = [locator]
        _predicate.locator_info = locator
        return _predicate

# By 모킹 클래스
class By:
    ID = "id"
    CSS_SELECTOR = "css selector"
    XPATH = "xpath"
    TAG_NAME = "tag name"

# 4. 세션 및 팝업 처리
def handle_cookie_popup(driver):
    """섀도우 DOM을 고려하여 쿠키 동의 팝업을 처리합니다."""
    logging.info("쿠키 동의 팝업 확인을 시작합니다.")
    try:
        page = driver.page
        
        # 섀도우 DOM 호스트 찾기
        shadow_host_selector = "kc-global-cookie-banner"
        try:
            shadow_host = page.wait_for_selector(shadow_host_selector, timeout=20000)
            logging.info(f"'{shadow_host_selector}' (섀도우 호스트)를 찾았습니다.")
        except PlaywrightTimeoutError:
            logging.info("쿠키 팝업이 발견되지 않았습니다. 이미 처리되었을 수 있습니다.")
            return True
        
        # 섀도우 DOM 내부로 진입
        try:
            shadow_root = shadow_host.evaluate_handle("element => element.shadowRoot")
        except Exception as e:
            logging.warning(f"섀도우 DOM 접근 실패: {e}")
            return True
        
        # 동의 버튼 찾기 및 클릭
        agree_button_selector = "button.button.-rounded.-confirm"
        try:
            # 직접 섀도우 DOM에서 버튼 찾기
            button_found = shadow_root.evaluate(f"""
                (shadowRoot) => {{
                    const button = shadowRoot.querySelector('{agree_button_selector}');
                    if (button) {{
                        button.click();
                        return true;
                    }}
                    return false;
                }}
            """)
            
            if button_found:
                logging.info("✅ 쿠키 동의 버튼을 성공적으로 클릭했습니다.")
                random_delay(2, 3)
                return True
            else:
                logging.info("쿠키 동의 버튼을 찾을 수 없습니다.")
                return True
                
        except Exception as e:
            logging.warning(f"동의 버튼 클릭 실패: {e}")
            return True
            
    except Exception as e:
        logging.error(f"❌ 쿠키 팝업 처리 중 오류 발생: {e}")
        driver.save_screenshot(f"debug_cookie_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        return False

def save_cookies(driver):
    """현재 세션의 쿠키를 저장합니다."""
    try:
        cookies = driver.get_cookies()
        with open(COOKIE_FILE, 'wb') as f:
            pickle.dump(cookies, f)
        logging.info(f"로그인 세션 쿠키를 '{COOKIE_FILE}'에 저장했습니다.")
    except Exception as e:
        logging.error(f"쿠키 저장 실패: {e}")

def load_cookies(driver):
    """저장된 쿠키를 로드하여 세션을 복원합니다."""
    if not os.path.exists(COOKIE_FILE):
        logging.info("저장된 쿠키 파일이 없습니다.")
        return False
    
    try:
        driver.get(f"{BASE_URL}/kr/ko")
        handle_cookie_popup(driver)
        
        with open(COOKIE_FILE, 'rb') as f:
            cookies = pickle.load(f)
        
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except Exception as e:
                logging.debug(f"쿠키 추가 실패 (무시됨): {e}")
        
        driver.refresh()
        random_delay(3, 4)
        
        if is_logged_in(driver):
            logging.info("✅ 쿠키를 통해 세션 복원에 성공했습니다.")
            return True
        else:
            logging.warning("쿠키 세션이 만료되었습니다.")
            return False
            
    except Exception as e:
        logging.error(f"쿠키 로드 중 오류: {e}")
        return False

def is_logged_in(driver):
    """로그인 상태 확인 함수"""
    try:
        current_url = driver.current_url
        logging.debug(f"현재 URL 확인: {current_url}")
        
        if "/login" not in current_url:
            logging.info(f"로그인 성공 - URL 변경됨: {current_url}")
            return True
            
        return False
    except Exception as e:
        logging.error(f"로그인 상태 확인 중 오류: {e}")
        return False

@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(Exception),
    reraise=True
)
def do_korean_air_login(driver, user_id: str, password: str):
    """대한항공 로그인 함수"""
    logging.info(f"대한항공 로그인을 시도합니다. (ID: {user_id})")
    
    try:
        login_url = "https://www.koreanair.com/login?returnUrl=%2F"
        driver.get(login_url)
        wait = WebDriverWait(driver, DEFAULT_TIMEOUT)

        handle_cookie_popup(driver)
        
        # 로그인 페이지 로드 대기
        try:
            wait.until(EC.presence_of_element_located((By.ID, "main-booking-widget")))
        except TimeoutException:
            try:
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "ke-text-input, form, .login")))
                logging.info("대체 선택자로 페이지 로드 확인됨")
            except TimeoutException:
                logging.warning("페이지 로드 확인 실패했지만 계속 진행")
        
        random_delay(2, 3)
        
        # ID/PW 입력창 찾기
        logging.info("ID/PW 입력창을 찾습니다...")
        id_selector = 'ke-text-input[formcontrolname="userId"] input'
        pw_selector = 'ke-password-input[formcontrolname="password"] input'
        
        id_field = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, id_selector)))
        pw_field = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, pw_selector)))

        # ID 입력
        try:
            human_like_click(driver, id_field)
            random_delay(0.4, 0.8)
            id_field.clear()
            random_delay(0.6, 1.1)
            human_like_typing(id_field, user_id)
            logging.info(f"ID 입력 완료: {user_id}")
        except Exception as e_id_action:
            logging.error(f"ID 입력 필드 처리 중 오류: {e_id_action}", exc_info=True)
            driver.save_screenshot(f"debug_id_input_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            raise

        random_delay(0.8, 1.5)

        # 비밀번호 입력
        try:
            human_like_click(driver, pw_field)
            random_delay(0.3, 0.7)
            pw_field.clear()
            random_delay(0.5, 1.0)
            human_like_typing(pw_field, password)
            logging.info("비밀번호 입력 완료.")
        except Exception as e_pw_action:
            logging.error(f"비밀번호 입력 필드 처리 중 오류: {e_pw_action}", exc_info=True)
            driver.save_screenshot(f"debug_pw_input_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            raise

        random_delay(1.5, 3.0)

        # 로그인 버튼 클릭
        login_button_selectors = [
            {"by": By.CSS_SELECTOR, "value": "button.login__submit-act", "desc": "메인 로그인 버튼 클래스"},
            {"by": By.CSS_SELECTOR, "value": "button[data-click-name='Log-in']", "desc": "data 속성 로그인 버튼"},
            {"by": By.CSS_SELECTOR, "value": "button[type='submit']", "desc": "Submit 타입 버튼"},
            {"by": By.XPATH, "value": "//button[contains(text(), '로그인')]", "desc": "로그인 텍스트 버튼"},
            {"by": By.ID, "value": "btn-login", "desc": "ID 기반 로그인 버튼 (백업)"}
        ]

        login_clicked = False
        for sel_info in login_button_selectors:
            try:
                logging.debug(f"로그인 버튼 찾기 시도: {sel_info['desc']}")
                login_button = wait.until(EC.element_to_be_clickable((sel_info["by"], sel_info["value"])))
                logging.info(f"로그인 버튼 찾음 ({sel_info['desc']}). 클릭 시도.")
                human_like_click(driver, login_button)
                login_clicked = True
                break
            except TimeoutException:
                logging.debug(f"로그인 버튼 ({sel_info['desc']}) 시간 내 찾을 수 없음.")
                continue
            except Exception as e_click_login:
                logging.warning(f"로그인 버튼 ({sel_info['desc']}) 클릭 중 오류: {e_click_login}. JavaScript 클릭 시도.")
                try:
                    driver.execute_script("arguments[0].scrollIntoView(true);", login_button)
                    random_delay(0.3, 0.6)
                    driver.execute_script("arguments[0].click();", login_button)
                    logging.info(f"JavaScript로 로그인 버튼 ({sel_info['desc']}) 클릭 성공.")
                    login_clicked = True
                    break
                except Exception as e_js_click:
                    logging.error(f"JavaScript로 로그인 버튼 ({sel_info['desc']}) 클릭 실패: {e_js_click}")
                    continue

        if not login_clicked:
            logging.error("모든 방법으로 로그인 버튼을 클릭하지 못했습니다.")
            driver.save_screenshot(f"debug_login_btn_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            raise TimeoutException("로그인 버튼 클릭 최종 실패")

        logging.info("로그인 정보 제출 완료. 로그인 결과를 기다립니다...")
        random_delay(4.0, 7.0)

        # 로그인 성공 확인
        login_check_attempts = 0
        max_login_check_attempts = 5
        
        while login_check_attempts < max_login_check_attempts:
            if is_logged_in(driver):
                logging.info("✅ 로그인에 성공했습니다.")
                save_cookies(driver)
                return True
            
            login_check_attempts += 1
            logging.info(f"로그인 확인 시도 {login_check_attempts}/{max_login_check_attempts}")
            random_delay(2, 3)
        
        # 로그인 실패 시 현재 페이지 상태 확인
        current_url = driver.current_url
        logging.error(f"로그인 실패. 현재 URL: {current_url}")
        driver.save_screenshot(f"debug_login_failed_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        return False

    except Exception as e:
        logging.error(f"로그인 과정 중 오류 발생: {e}", exc_info=True)
        driver.save_screenshot(f"debug_login_error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        return False

@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(Exception),
    reraise=True
)
def check_seat_availability(driver, search_info: dict):
    """설정된 정보에 따라 마일리지 좌석을 검색하고 결과를 반환합니다."""
    desc = search_info['description']
    origin = search_info['origin']
    dest = search_info['destination']
    dep_date_str = search_info['departure_date']
    cabin = search_info['cabin_class']
    trip_type = search_info.get('trip_type', 'OW')
    
    # 추가 정보들
    frequent_flyer_number = search_info.get('frequent_flyer_number')
    last_name = search_info.get('last_name')
    first_name = search_info.get('first_name')
    
    logging.info(f"--- '{desc}' 검색 시작 ---")
    logging.info(f"여행 타입: {'왕복' if trip_type == 'RT' else '편도'}")
    if frequent_flyer_number:
        logging.info(f"마일리지 번호: {frequent_flyer_number}")
    
    try:
        driver.get(f"{BASE_URL}/kr/ko")
        wait = WebDriverWait(driver, DEFAULT_TIMEOUT)
        
        # 빠른 예매 위젯 로드 대기
        wait.until(EC.visibility_of_element_located((By.ID, "main-booking-widget")))
        random_delay(2, 3)
        
        # 마일리지 예매 탭 선택
        mileage_tab = wait.until(EC.element_to_be_clickable((By.ID, "tabBonusTrip")))
        human_like_click(driver, mileage_tab)
        random_delay(2, 3)
        
        # 여행 타입 선택
        if trip_type == 'OW':
            logging.info("편도 여행 타입으로 변경")
            try:
                ow_selectors = [
                    "input[name='tripType'][value='OW']",
                    "input[value='OW'][data-click-name*='One way']", 
                    "//input[@name='tripType' and @value='OW']",
                    "//label[contains(text(), '편도')]/preceding-sibling::input",
                    "//label[contains(text(), '편도')]"
                ]
                
                ow_selected = False
                for selector in ow_selectors:
                    try:
                        if selector.startswith("//"):
                            element = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                        else:
                            element = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
                        
                        if element.tag_name.lower() == 'input':
                            driver.execute_script("arguments[0].click();", element)
                        else:
                            human_like_click(driver, element)
                            
                        logging.info("편도 여행 타입 선택됨")
                        ow_selected = True
                        break
                    except (TimeoutException, NoSuchElementException):
                        continue
                
                if not ow_selected:
                    logging.warning("편도 선택 실패, 기본값(왕복)으로 진행")
                    
                random_delay(1, 2)
                
            except Exception as e:
                logging.warning(f"편도 여행 타입 선택 중 오류: {e}")
        else:
            logging.info("왕복 여행 (기본값 유지)")
        
        # 출발지 선택
        logging.info(f"출발지 선택: {origin}")
        departure_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.quickbookings__location.-from")))
        human_like_click(driver, departure_btn)
        random_delay(1, 2)

        # 출발지 입력
        airport_input = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "input.auto-search__text")))
        airport_input.clear()
        human_like_typing(airport_input, origin)
        random_delay(2, 3)
 
        # 검색 결과 선택
        search_results = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "#combobox-list li:first-child")))
        human_like_click(driver, search_results)
        random_delay(1, 2)

        # 도착지 선택
        logging.info(f"도착지 선택: {dest}")
        destination_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.quickbookings__location.-to")))
        human_like_click(driver, destination_btn)
        random_delay(1, 2)
 
        # 도착지 입력
        airport_input = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "input.auto-search__text")))
        airport_input.clear()
        human_like_typing(airport_input, dest)
        random_delay(2, 3)
 
        # 검색 결과 선택
        search_results = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "#combobox-list li:first-child")))
        human_like_click(driver, search_results)
        random_delay(1, 2)
         
        # 날짜 선택
        logging.info(f"날짜 선택: {dep_date_str}")
        date_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.quickbookings__datepicker")))
        human_like_click(driver, date_btn)
        random_delay(3, 4)
        
        # 달력 팝업 로드 대기
        wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, ".datepicker__contents, .dialog__contents")))
        random_delay(2, 3)
        
        # 출발 날짜 파싱
        from datetime import datetime
        target_date = datetime.strptime(dep_date_str, '%Y-%m-%d')
        target_year = target_date.year
        target_month = target_date.month
        target_day = target_date.day
        
        # 목표 월까지 이동
        month_found = False
        max_navigation_attempts = 12
        
        for attempt in range(max_navigation_attempts):
            try:
                month_element = driver.find_element(By.ID, f"month{target_year}{target_month:02d}")
                if month_element.is_displayed():
                    month_found = True
                    logging.info(f"목표 월 찾음: {target_year}년 {target_month}월")
                    break
            except NoSuchElementException:
                pass
            
            try:
                next_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button.datepicker__next")))
                human_like_click(driver, next_btn)
                logging.info(f"다음 달로 이동 중... (시도 {attempt + 1}/{max_navigation_attempts})")
                random_delay(2, 3)
            except (TimeoutException, NoSuchElementException):
                logging.warning("다음 달 버튼을 찾을 수 없음")
                break
        
        if month_found:
            # 날짜 클릭
            try:
                date_selectors = [
                    f"//div[@id='month{target_year}{target_month:02d}']//td[contains(@class, 'datepicker__td') and contains(@class, '-available') and not(contains(@class, '-unavailable'))]//span[text()='{target_day}']/..",
                    f"//div[@id='month{target_year}{target_month:02d}']//td[@role='button' and contains(@class, '-available')]//span[text()='{target_day}']/..",
                    f"//div[@id='month{target_year}{target_month:02d}']//span[text()='{target_day}']/parent::td[contains(@class, '-available')]"
                ]
                
                date_clicked = False
                for selector in date_selectors:
                    try:
                        date_cell = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                        human_like_click(driver, date_cell)
                        logging.info(f"출발 날짜 선택됨: {target_year}-{target_month:02d}-{target_day:02d}")
                        date_clicked = True
                        break
                    except (TimeoutException, NoSuchElementException):
                        continue
                
                if not date_clicked:
                    logging.warning(f"날짜 {target_day}일 클릭 실패")
                    
                random_delay(2, 3)
                
                # 왕복일 경우 복귀 날짜도 선택
                if trip_type == 'RT':
                    return_date = search_info.get('return_date')
                    if return_date:
                        return_target_date = datetime.strptime(return_date, '%Y-%m-%d')
                        return_year = return_target_date.year
                        return_month = return_target_date.month
                        return_day = return_target_date.day
                        
                        return_selectors = [
                            f"//div[@id='month{return_year}{return_month:02d}']//td[contains(@class, 'datepicker__td') and contains(@class, '-available')]//span[text()='{return_day}']/..",
                            f"//div[@id='month{return_year}{return_month:02d}']//td[@role='button' and contains(@class, '-available')]//span[text()='{return_day}']/.."
                        ]
                        
                        for selector in return_selectors:
                            try:
                                return_date_cell = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                                human_like_click(driver, return_date_cell)
                                logging.info(f"복귀 날짜 선택됨: {return_year}-{return_month:02d}-{return_day:02d}")
                                break
                            except (TimeoutException, NoSuchElementException):
                                continue
                        
                        random_delay(2, 3)
                
            except Exception as e:
                logging.warning(f"날짜 선택 실패: {e}")
        else:
            logging.error(f"목표 월을 찾을 수 없음: {target_year}년 {target_month}월")
        
        random_delay(2, 3)
        
        # 검색 버튼 클릭
        logging.info("항공편 검색 시작")
        search_btn = wait.until(EC.element_to_be_clickable((By.ID, "quickbookingOnSearch")))
        human_like_click(driver, search_btn)
        
        logging.info("검색 결과를 기다립니다...")
        # 결과 페이지 로딩 대기 (기존 선택자 유지)
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".search-result, .flight-list, .booking-result")))
        random_delay(3, 5)
        
        # 좌석 확인 (기존 로직 유지하되 약간 확장)
        cabin_selectors = []
        if cabin == 'economy':
            cabin_selectors = [
                "button:not([disabled])[class*='economy']",
                "button:not([disabled])[class*='Economy']", 
                ".available[class*='economy']",
                ".available[class*='Economy']",
                "button:not([disabled])[data-cabin*='economy']",
                "button:not([disabled])[data-cabin*='Economy']"
            ]
        else:
            cabin_selectors = [
                f"button:not([disabled])[class*='{cabin}']",
                f".available[class*='{cabin}']",
                f"button:not([disabled])[data-cabin*='{cabin}']"
            ]
        
        available_seats = []
        for selector in cabin_selectors:
            try:
                seats = driver.find_elements(By.CSS_SELECTOR, selector)
                if seats:
                    available_seats.extend(seats)
                    break
            except Exception:
                continue
        
        if available_seats:
            logging.info(f"✅ 좌석 발견! [{desc}] - {len(available_seats)}개 좌석")
            return True
        else:
            logging.info(f"❌ 좌석 없음. [{desc}]")
            return False
            
    except Exception as e:
        logging.error(f"'{desc}' 검색 중 오류 발생: {e}", exc_info=True)
        driver.save_screenshot(f"debug_search_error_{desc.replace('/', '_')}.png")
        raise

def main():
    """메인 함수"""
    setup_logging()
    logging.info("="*55)
    logging.info("  대한항공 마일리지 좌석 확인 스크립트 시작 (Playwright Stealth)")
    logging.info("="*55)
    
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        global_settings = config.get('global_settings', {})
        searches = config.get('searches', [])
    except Exception as e:
        logging.critical(f"설정 파일({CONFIG_FILE}) 로드 실패: {e}")
        return

    USER_ID = os.getenv("KOREAN_AIR_ID")
    USER_PASSWORD = os.getenv("KOREAN_AIR_PASSWORD")
    if not USER_ID or not USER_PASSWORD:
        logging.critical(".env 파일에 KOREAN_AIR_ID와 KOREAN_AIR_PASSWORD를 설정해주세요.")
        return

    driver = None
    try:
        driver = init_driver()
        
        # 스텔스 모드 상태 확인
        if driver.pw_objects.get('stealth_applied'):
            logging.info("🥷 스텔스 모드로 실행 중입니다.")
        
        login_success = load_cookies(driver)
        if not login_success:
            login_success = do_korean_air_login(driver, USER_ID, USER_PASSWORD)

        if not login_success:
            logging.critical("로그인에 최종 실패하여 스크립트를 종료합니다.")
            return

        logging.info("로그인 성공! 검색 시작...")

        # 검색 루프
        while True:
            active_searches = [s for s in searches if s.get('enabled', True)]
            if not active_searches:
                logging.info("모든 검색 항목이 비활성화되어 종료합니다.")
                break
            
            for search_item in active_searches:
                try:
                    if check_seat_availability(driver, search_item):
                        # 좌석 발견 시 알림
                        title = "🎉 대한항공 마일리지 좌석 발견!"
                        message = f"항공편: {search_item['description']}\n"
                        message += f"경로: {search_item['origin']} → {search_item['destination']}\n"
                        message += f"날짜: {search_item['departure_date']}\n"
                        message += f"좌석 등급: {search_item['cabin_class']}\n"
                        message += f"확인 시간: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                        
                        send_telegram_alert(title, message)
                        logging.info(f"✅ 좌석 발견 알림 전송: {search_item['description']}")
                        
                        # 발견된 검색은 비활성화
                        search_item['enabled'] = False
                        
                except Exception as e:
                    logging.error(f"'{search_item['description']}' 확인 중 오류: {e}")

                # 검색 간 지연
                delay_range = global_settings.get('delay_between_searches_seconds', [15, 30])
                if isinstance(delay_range, list) and len(delay_range) == 2:
                    delay_time = random.uniform(delay_range[0], delay_range[1])
                else:
                    delay_time = delay_range if isinstance(delay_range, (int, float)) else 15
                
                logging.info(f"다음 검색까지 {delay_time:.1f}초 대기")
                time.sleep(delay_time)

            # 설정 파일 업데이트
            try:
                with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                    yaml.dump(config, f, allow_unicode=True, sort_keys=False, indent=2)
            except Exception as e:
                logging.error(f"설정 파일 업데이트 실패: {e}")
            
            interval = global_settings.get('run_interval_minutes', 60)
            logging.info(f"다음 검색까지 {interval}분 대기합니다.")
            time.sleep(interval * 60)

    except KeyboardInterrupt:
        logging.info("스크립트가 사용자에 의해 중단되었습니다.")
    except Exception as e:
        logging.critical(f"메인 로직 실행 중 심각한 오류 발생: {e}", exc_info=True)
    finally:
        if driver:
            logging.info("브라우저를 종료합니다.")
            driver.quit()
        logging.info("="*55)
        logging.info("  스크립트 종료")
        logging.info("="*55)

def create_sample_config():
    """샘플 설정 파일을 생성합니다."""
    sample_config = {
        'global_settings': {
            'delay_between_searches_seconds': [15, 30],
            'run_interval_minutes': 60,
            'use_undetected_chromedriver': True  # Playwright에서는 무시됨
        },
        'searches': [
            {
                'enabled': True,
                'description': "뉴욕-인천 일반석 (2025.10.13)",
                'origin': "JFK",
                'destination': "ICN",
                'departure_date': "2025-10-13",
                'trip_type': "OW",
                'return_date': None,
                'cabin_class': "economy",
                'last_notified': None,
                'frequent_flyer_number': "121519159972",
                'last_name': "JANG",
                'first_name': "CHANGHWAN"
            }
        ]
    }
    
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            yaml.dump(sample_config, f, allow_unicode=True, sort_keys=False, indent=2)
        logging.info(f"샘플 설정 파일 '{CONFIG_FILE}'을 생성했습니다.")
        print(f"\n✅ 샘플 설정 파일이 '{CONFIG_FILE}'에 생성되었습니다.")
        print("파일을 열어서 원하는 항공편 정보로 수정한 후 다시 실행해주세요.\n")
    except Exception as e:
        logging.error(f"샘플 설정 파일 생성 실패: {e}")

if __name__ == "__main__":
    if not os.path.exists(CONFIG_FILE):
        setup_logging()
        create_sample_config()
    else:
        main()