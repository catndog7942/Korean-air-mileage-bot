# 최종 봇 탐지 우회 솔루션 - 모든 기법 조합
# 설치 필요: pip install selenium-wire selenium-stealth fake-useragent

import os
import time
import random
import json
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium_stealth import stealth
from fake_useragent import UserAgent
import logging

class UltimateStealthChecker:
    def __init__(self):
        self.driver = None
        self.ua = UserAgent()
        self.session_data = {}
        
    def generate_realistic_fingerprint(self):
        """실제 사용자의 브라우저 핑거프린트 생성"""
        fingerprints = {
            "screen": {
                "width": random.choice([1920, 1366, 1536, 1440, 1600]),
                "height": random.choice([1080, 768, 864, 900, 900]),
                "colorDepth": 24,
                "pixelDepth": 24
            },
            "navigator": {
                "language": "ko-KR",
                "languages": ["ko-KR", "ko", "en-US", "en"],
                "platform": "Win32",
                "cookieEnabled": True,
                "doNotTrack": None,
                "hardwareConcurrency": random.choice([4, 8, 12, 16]),
                "maxTouchPoints": 0,
                "vendor": "Google Inc.",
                "vendorSub": "",
                "productSub": "20030107"
            },
            "webgl": {
                "vendor": "Intel Inc.",
                "renderer": random.choice([
                    "Intel Iris OpenGL Engine",
                    "Intel HD Graphics 620",
                    "Intel UHD Graphics 620",
                    "Intel Iris Pro 5200"
                ])
            },
            "timezone": "Asia/Seoul",
            "locale": "ko-KR"
        }
        return fingerprints
    
    def init_ultimate_stealth_driver(self):
        """최종 봇 탐지 우회 드라이버 초기화"""
        logging.info("🚀 최종 봇 탐지 우회 드라이버 초기화 시작")
        
        fingerprint = self.generate_realistic_fingerprint()
        
        options = webdriver.ChromeOptions()
        
        # 1. 기본 스텔스 옵션들
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument(f"--window-size={fingerprint['screen']['width']},{fingerprint['screen']['height']}")
        options.add_argument("--start-maximized")
        
        # 2. 고급 봇 탐지 우회 옵션들
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # 3. 추가 우회 옵션들
        advanced_options = [
            "--disable-extensions",
            "--disable-plugins-discovery", 
            "--disable-web-security",
            "--disable-features=VizDisplayCompositor",
            "--disable-ipc-flooding-protection",
            "--disable-renderer-backgrounding",
            "--disable-backgrounding-occluded-windows",
            "--disable-client-side-phishing-detection",
            "--disable-sync",
            "--disable-translate",
            "--hide-scrollbars",
            "--disable-logging",
            "--disable-dev-tools",
            "--no-first-run",
            "--disable-default-apps",
            "--disable-popup-blocking",
            "--disable-hang-monitor",
            "--disable-prompt-on-repost",
            "--metrics-recording-only",
            "--password-store=basic",
            "--use-mock-keychain",
            "--ignore-certificate-errors",
            "--ignore-ssl-errors",
            "--ignore-certificate-errors-spki-list",
            "--allow-running-insecure-content",
            "--disable-component-extensions-with-background-pages",
            "--disable-permissions-api",
            "--disable-background-networking",
            "--disable-background-timer-throttling",
            "--disable-search-engine-choice-screen"
        ]
        
        for option in advanced_options:
            options.add_argument(option)
        
        # 4. 실제 사용자 환경 시뮬레이션
        prefs = {
            "profile.default_content_setting_values": {
                "notifications": random.choice([1, 2]),
                "media_stream": random.choice([1, 2]),
                "geolocation": random.choice([1, 2])
            },
            "profile.default_content_settings.popups": random.choice([0, 1]),
            "profile.managed_default_content_settings.images": 1,
            "profile.password_manager_enabled": True,
            "credentials_enable_service": True,
            "profile.password_manager_leak_detection": True,
            "intl.accept_languages": "ko-KR,ko,en-US,en",
            "browser.startup.homepage": random.choice([
                "https://www.google.com",
                "https://www.naver.com",
                "about:blank"
            ]),
            "search.suggest.enabled": True,
            "alternate_error_pages.enabled": True,
            "dns_prefetching.enabled": True,
            "safebrowsing.enabled": True,
            # 브라우저 사용 히스토리 시뮬레이션
            "browser.cache.disk.enable": True,
            "browser.cache.memory.enable": True,
            "network.cookie.cookieBehavior": 0,
            "privacy.trackingprotection.enabled": False
        }
        options.add_experimental_option("prefs", prefs)
        
        # 5. 랜덤 User-Agent 설정
        current_ua = self.ua.random
        options.add_argument(f"--user-agent={current_ua}")
        
        try:
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=options)
            
            # 6. 고급 JavaScript 우회 스크립트 실행
            self.apply_advanced_stealth_scripts(fingerprint)
            
            # 7. selenium-stealth 적용 (보완적 역할)
            try:
                stealth(self.driver,
                        languages=fingerprint['navigator']['languages'],
                        vendor=fingerprint['navigator']['vendor'],
                        platform=fingerprint['navigator']['platform'],
                        webgl_vendor=fingerprint['webgl']['vendor'],
                        renderer=fingerprint['webgl']['renderer'],
                        fix_hairline=False,
                        )
                logging.info("✅ selenium-stealth 보완 적용 완료")
            except Exception as e:
                logging.warning(f"selenium-stealth 적용 실패 (계속 진행): {e}")
            
            # 8. 브라우저 예열 (실제 사용자 패턴 시뮬레이션)
            self.warmup_browser()
            
            logging.info("✅ 최종 봇 탐지 우회 드라이버 초기화 완료")
            return self.driver
            
        except Exception as e:
            logging.error(f"드라이버 초기화 실패: {e}")
            raise
    
    def apply_advanced_stealth_scripts(self, fingerprint):
        """고급 스텔스 JavaScript 스크립트 적용"""
        logging.info("고급 스텔스 스크립트 적용 중...")
        
        # 메인 우회 스크립트
        main_script = f"""
        // 1. 모든 webdriver 관련 속성 제거
        Object.defineProperty(navigator, 'webdriver', {{
            get: () => undefined,
        }});
        
        delete navigator.__proto__.webdriver;
        delete navigator.webdriver;
        
        // 2. Chrome 객체 완전 시뮬레이션
        window.chrome = {{
            runtime: {{
                onConnect: null,
                onMessage: null,
                sendMessage: function() {{}},
                connect: function() {{
                    return {{
                        onMessage: {{addListener: function() {{}}}},
                        onDisconnect: {{addListener: function() {{}}}},
                        postMessage: function() {{}}
                    }};
                }},
                getManifest: function() {{
                    return {{
                        name: "Chrome",
                        version: "137.0.0.0",
                        manifest_version: 2
                    }};
                }}
            }},
            loadTimes: function() {{
                return {{
                    commitLoadTime: performance.now() / 1000 - Math.random(),
                    finishDocumentLoadTime: performance.now() / 1000 - Math.random(),
                    startLoadTime: performance.now() / 1000 - Math.random() * 2,
                    navigationStart: performance.now() - Math.random() * 1000,
                    wasAlternateProtocolAvailable: Math.random() > 0.5,
                    wasFetchedViaSpdy: Math.random() > 0.5,
                    wasNpnNegotiated: Math.random() > 0.5,
                    connectionInfo: 'h2',
                    npnNegotiatedProtocol: 'h2',
                    requestTime: performance.now() / 1000 - Math.random() * 2
                }};
            }},
            csi: function() {{
                return {{
                    onloadT: performance.now(),
                    startE: performance.now() - Math.random() * 1000,
                    tran: Math.floor(Math.random() * 20) + 10,
                    pageT: performance.now() - Math.random() * 1000
                }};
            }},
            app: {{
                isInstalled: false,
                InstallState: {{
                    DISABLED: 'disabled',
                    INSTALLED: 'installed',
                    NOT_INSTALLED: 'not_installed'
                }},
                getDetails: function() {{ return null; }},
                runningState: function() {{ return "running"; }}
            }}
        }};
        
        // 3. Navigator 속성 완전 시뮬레이션
        Object.defineProperty(navigator, 'languages', {{
            get: () => {json.dumps(fingerprint['navigator']['languages'])},
        }});
        
        Object.defineProperty(navigator, 'language', {{
            get: () => '{fingerprint['navigator']['language']}',
        }});
        
        Object.defineProperty(navigator, 'platform', {{
            get: () => '{fingerprint['navigator']['platform']}',
        }});
        
        Object.defineProperty(navigator, 'hardwareConcurrency', {{
            get: () => {fingerprint['navigator']['hardwareConcurrency']},
        }});
        
        Object.defineProperty(navigator, 'deviceMemory', {{
            get: () => {random.choice([4, 8, 16])},
        }});
        
        // 4. Screen 속성 시뮬레이션
        Object.defineProperty(screen, 'width', {{
            get: () => {fingerprint['screen']['width']},
        }});
        
        Object.defineProperty(screen, 'height', {{
            get: () => {fingerprint['screen']['height']},
        }});
        
        Object.defineProperty(screen, 'availWidth', {{
            get: () => {fingerprint['screen']['width']},
        }});
        
        Object.defineProperty(screen, 'availHeight', {{
            get: () => {fingerprint['screen']['height'] - 40},
        }});
        
        Object.defineProperty(screen, 'colorDepth', {{
            get: () => {fingerprint['screen']['colorDepth']},
        }});
        
        Object.defineProperty(screen, 'pixelDepth', {{
            get: () => {fingerprint['screen']['pixelDepth']},
        }});
        
        // 5. 플러그인 시뮬레이션
        Object.defineProperty(navigator, 'plugins', {{
            get: function() {{
                return [
                    {{
                        0: {{type: "application/x-google-chrome-pdf", suffixes: "pdf", description: "Portable Document Format"}},
                        description: "Portable Document Format",
                        filename: "internal-pdf-viewer",
                        length: 1,
                        name: "Chrome PDF Plugin"
                    }},
                    {{
                        0: {{type: "application/pdf", suffixes: "pdf", description: ""}},
                        description: "",
                        filename: "mhjfbmdgcfjbbpaeojofohoefgiehjai",
                        length: 1,
                        name: "Chrome PDF Viewer"
                    }},
                    {{
                        0: {{type: "application/x-nacl", suffixes: "", description: "Native Client Executable"}},
                        1: {{type: "application/x-pnacl", suffixes: "", description: "Portable Native Client Executable"}},
                        description: "",
                        filename: "internal-nacl-plugin",
                        length: 2,
                        name: "Native Client"
                    }}
                ];
            }}
        }});
        
        // 6. 권한 API 우회
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
                Promise.resolve({{ state: Notification.permission }}) :
                originalQuery(parameters)
        );
        
        // 7. WebGL 핑거프린팅 우회
        const getParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {{
            if (parameter === 37445) {{
                return '{fingerprint['webgl']['vendor']}';
            }}
            if (parameter === 37446) {{
                return '{fingerprint['webgl']['renderer']}';
            }}
            const result = getParameter.call(this, parameter);
            return result;
        }};
        
        // 8. Canvas 핑거프린팅 우회 (고급 노이즈 추가)
        const originalToDataURL = HTMLCanvasElement.prototype.toDataURL;
        HTMLCanvasElement.prototype.toDataURL = function(type) {{
            const context = this.getContext('2d');
            if (context) {{
                const imageData = context.getImageData(0, 0, this.width, this.height);
                const data = imageData.data;
                
                // 미세한 노이즈 추가 (탐지 회피)
                for (let i = 0; i < data.length; i += 4) {{
                    if (Math.random() < 0.001) {{
                        data[i] = Math.min(255, data[i] + Math.floor(Math.random() * 3) - 1);
                        data[i + 1] = Math.min(255, data[i + 1] + Math.floor(Math.random() * 3) - 1);
                        data[i + 2] = Math.min(255, data[i + 2] + Math.floor(Math.random() * 3) - 1);
                    }}
                }}
                
                context.putImageData(imageData, 0, 0);
            }}
            return originalToDataURL.apply(this, arguments);
        }};
        
        // 9. AudioContext 핑거프린팅 우회
        const originalCreateOscillator = AudioContext.prototype.createOscillator;
        AudioContext.prototype.createOscillator = function() {{
            const oscillator = originalCreateOscillator.call(this);
            const originalStart = oscillator.start;
            oscillator.start = function(when) {{
                const noise = Math.random() * 0.0001;
                return originalStart.call(this, when + noise);
            }};
            return oscillator;
        }};
        
        // 10. 시간대 정보 조작
        Date.prototype.getTimezoneOffset = function() {{
            return -540; // 한국 시간대
        }};
        
        // 11. 배터리 API 우회
        if (navigator.getBattery) {{
            navigator.getBattery = function() {{
                return Promise.resolve({{
                    charging: true,
                    chargingTime: Infinity,
                    dischargingTime: Infinity,
                    level: 1.0
                }});
            }};
        }}
        
        // 12. 실제 사용자 활동 시뮬레이션
        let userActivityCount = 0;
        const simulateUserActivity = () => {{
            userActivityCount++;
            
            // 마우스 움직임
            const mouseEvent = new MouseEvent('mousemove', {{
                clientX: Math.random() * window.innerWidth,
                clientY: Math.random() * window.innerHeight,
                bubbles: true
            }});
            document.dispatchEvent(mouseEvent);
            
            // 키보드 이벤트 (가끔)
            if (Math.random() > 0.8) {{
                const keyEvent = new KeyboardEvent('keydown', {{
                    key: String.fromCharCode(Math.floor(Math.random() * 26) + 97),
                    bubbles: true
                }});
                document.dispatchEvent(keyEvent);
            }}
            
            // 스크롤 이벤트 (가끔)
            if (Math.random() > 0.7) {{
                window.scrollBy(0, Math.random() * 100 - 50);
            }}
        }};
        
        // 주기적 사용자 활동 시뮬레이션
        setInterval(simulateUserActivity, 2000 + Math.random() * 3000);
        
        // 13. 브라우저 히스토리 시뮬레이션
        Object.defineProperty(window.history, 'length', {{
            get: () => Math.floor(Math.random() * 50) + 5
        }});
        
        // 14. 성능 API 조작
        if (window.performance && window.performance.memory) {{
            Object.defineProperty(window.performance.memory, 'usedJSHeapSize', {{
                get: () => Math.floor(Math.random() * 50000000) + 10000000
            }});
            Object.defineProperty(window.performance.memory, 'totalJSHeapSize', {{
                get: () => Math.floor(Math.random() * 100000000) + 50000000
            }});
        }}
        
        console.log('🔥 고급 봇 탐지 우회 스크립트 적용 완료');
        """
        
        self.driver.execute_script(main_script)
        
        # 세션 데이터 저장
        self.session_data = {
            'fingerprint': fingerprint,
            'user_agent': self.driver.execute_script("return navigator.userAgent;"),
            'timestamp': time.time()
        }
        
        logging.info("✅ 고급 스텔스 스크립트 적용 완료")
    
    def warmup_browser(self):
        """브라우저 예열 - 실제 사용자 패턴 시뮬레이션"""
        logging.info("브라우저 예열 시작...")
        
        warmup_sites = [
            "https://www.google.com",
            "https://www.naver.com"
        ]
        
        for site in warmup_sites:
            try:
                self.driver.get(site)
                time.sleep(random.uniform(2, 4))
                
                # 간단한 상호작용
                self.driver.execute_script("window.scrollBy(0, 300)")
                time.sleep(random.uniform(1, 2))
                
                # 마우스 클릭 시뮬레이션
                self.driver.execute_script("""
                    const event = new MouseEvent('click', {
                        clientX: Math.random() * 500 + 100,
                        clientY: Math.random() * 500 + 100,
                        bubbles: true
                    });
                    document.body.dispatchEvent(event);
                """)
                
                time.sleep(random.uniform(1, 2))
                
            except Exception as e:
                logging.warning(f"예열 사이트 {site} 접속 실패: {e}")
        
        logging.info("✅ 브라우저 예열 완료")
    
    def ultimate_page_navigation(self, url):
        """최종 페이지 이동 (모든 우회 기법 적용)"""
        logging.info(f"🎯 최종 페이지 이동: {url}")
        
        # 이전 페이지에서 자연스럽게 이동하는 패턴 시뮬레이션
        if self.driver.current_url != "data:,":
            # 현재 페이지에서 약간의 활동 후 이동
            time.sleep(random.uniform(1, 3))
            self.driver.execute_script("window.scrollBy(0, 100)")
            time.sleep(random.uniform(0.5, 1.5))
        
        # 페이지 이동
        self.driver.get(url)
        
        # 페이지 로드 후 자연스러운 대기
        time.sleep(random.uniform(3, 5))
        
        # 사람처럼 페이지 확인
        self.simulate_human_page_inspection()
        
        # 페이지 로드 성공 확인
        try:
            title = self.driver.title
            if title and len(title) > 0:
                logging.info(f"✅ 페이지 로드 성공: {title}")
                return True
            else:
                logging.warning("⚠️ 페이지 타이틀이 비어있음")
                return False
        except Exception as e:
            logging.error(f"페이지 로드 확인 실패: {e}")
            return False
    
    def simulate_human_page_inspection(self):
        """사람이 페이지를 확인하는 행동 시뮬레이션"""
        # 1. 페이지 상단부터 천천히 스크롤
        scroll_actions = [
            lambda: self.driver.execute_script("window.scrollTo(0, 0)"),  # 맨 위로
            lambda: time.sleep(random.uniform(0.8, 1.5)),
            lambda: self.driver.execute_script("window.scrollBy(0, 200)"),  # 조금 스크롤
            lambda: time.sleep(random.uniform(1, 2)),
            lambda: self.driver.execute_script("window.scrollBy(0, 300)"),  # 더 스크롤
            lambda: time.sleep(random.uniform(0.5, 1.2)),
            lambda: self.driver.execute_script("window.scrollBy(0, -100)"),  # 약간 위로
        ]
        
        for action in scroll_actions:
            try:
                action()
            except:
                pass
        
        # 2. 마우스 움직임 시뮬레이션
        for _ in range(random.randint(2, 4)):
            self.driver.execute_script(f"""
                const event = new MouseEvent('mousemove', {{
                    clientX: {random.randint(100, 1000)},
                    clientY: {random.randint(100, 600)},
                    bubbles: true
                }});
                document.dispatchEvent(event);
            """)
            time.sleep(random.uniform(0.3, 0.8))
    
    def ultimate_korean_air_login(self, user_id, password):
        """최종 대한항공 로그인 (모든 우회 기법 적용)"""
        logging.info(f"🎯 최종 대한항공 로그인 시도: {user_id}")
        
        try:
            # 1. 로그인 페이지로 이동
            login_url = "https://www.koreanair.com/login?returnUrl=%2F"
            if not self.ultimate_page_navigation(login_url):
                logging.error("로그인 페이지 이동 실패")
                return False
            
            # 2. 쿠키 팝업 처리 (고급 방식)
            self.handle_cookie_popup_ultimate()
            
            # 3. 페이지가 완전히 로드될 때까지 대기
            self.wait_for_page_ready()
            
            # 4. 로그인 폼 요소 찾기 (여러 방법 시도)
            id_field, pw_field, login_button = self.find_login_elements()
            
            if not all([id_field, pw_field, login_button]):
                logging.error("로그인 폼 요소를 찾을 수 없습니다")
                return False
            
            # 5. 사람처럼 ID 입력
            self.human_like_input(id_field, user_id, "ID")
            time.sleep(random.uniform(1, 2))
            
            # 6. 사람처럼 비밀번호 입력
            self.human_like_input(pw_field, password, "비밀번호")
            time.sleep(random.uniform(1.5, 2.5))
            
            # 7. 로그인 버튼 클릭 (고급 방식)
            self.ultimate_click(login_button, "로그인 버튼")
            
            # 8. 로그인 결과 대기 및 확인
            time.sleep(random.uniform(5, 8))
            
            # 9. 로그인 성공 여부 확인
            if self.verify_login_success():
                logging.info("🎉 최종 로그인 성공!")
                return True
            else:
                logging.error("❌ 로그인 실패")
                return False
                
        except Exception as e:
            logging.error(f"최종 로그인 중 오류: {e}")
            return False
    
    def handle_cookie_popup_ultimate(self):
        """최종 쿠키 팝업 처리"""
        logging.info("쿠키 팝업 처리 중...")
        
        try:
            # 쿠키 팝업이 나타날 시간 대기
            time.sleep(random.uniform(2, 4))
            
            # 섀도우 DOM 방식으로 쿠키 버튼 찾기
            shadow_host = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "kc-global-cookie-banner"))
            )
            
            # 섀도우 루트 접근
            shadow_root = self.driver.execute_script('return arguments[0].shadowRoot', shadow_host)
            
            if shadow_root:
                # 동의 버튼 찾기
                agree_button = shadow_root.find_element(By.CSS_SELECTOR, "button.button.-rounded.-confirm")
                
                if agree_button and agree_button.is_displayed():
                    # 사람처럼 버튼 클릭
                    self.ultimate_click(agree_button, "쿠키 동의")
                    time.sleep(random.uniform(1, 2))
                    logging.info("✅ 쿠키 동의 완료")
                    return True
                    
        except Exception as e:
            logging.info("쿠키 팝업이 없거나 이미 처리됨")
            
        return True
    
    def wait_for_page_ready(self):
        """페이지가 완전히 준비될 때까지 대기"""
        logging.info("페이지 준비 상태 확인 중...")
        
        # JavaScript로 페이지 로드 상태 확인
        WebDriverWait(self.driver, 30).until(
            lambda driver: driver.execute_script("return document.readyState") == "complete"
        )
        
        # 추가 대기 (AJAX 요청 등)
        time.sleep(random.uniform(2, 4))
        
        # jQuery가 있다면 AJAX 완료 대기
        try:
            WebDriverWait(self.driver, 10).until(
                lambda driver: driver.execute_script("return typeof jQuery === 'undefined' || jQuery.active === 0")
            )
        except:
            pass  # jQuery가 없으면 무시
        
        logging.info("✅ 페이지 준비 완료")
    
    def find_login_elements(self):
        """로그인 폼 요소들 찾기 (다중 전략)"""
        logging.info("로그인 폼 요소 검색 중...")
        
        # ID 필드 찾기
        id_selectors = [
            'ke-text-input[formcontrolname="userId"] input',
            'input[name="userId"]',
            'input[formcontrolname="userId"]',
            '#userId',
            'input[type="text"][placeholder*="아이디"]',
            'input[type="text"][placeholder*="ID"]'
        ]
        
        id_field = None
        for selector in id_selectors:
            try:
                id_field = WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                )
                logging.info(f"ID 필드 발견: {selector}")
                break
            except:
                continue
        
        # 비밀번호 필드 찾기
        pw_selectors = [
            'ke-password-input[formcontrolname="password"] input',
            'input[name="password"]',
            'input[formcontrolname="password"]',
            '#password',
            'input[type="password"]'
        ]
        
        pw_field = None
        for selector in pw_selectors:
            try:
                pw_field = WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                )
                logging.info(f"비밀번호 필드 발견: {selector}")
                break
            except:
                continue
        
        # 로그인 버튼 찾기
        login_selectors = [
            "button.login__submit-act",
            "button[data-click-name='Log-in']",
            "button[type='submit']",
            "//button[contains(text(), '로그인')]",
            "input[type='submit']",
            ".login-button"
        ]
        
        login_button = None
        for selector in login_selectors:
            try:
                if selector.startswith("//"):
                    login_button = WebDriverWait(self.driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                else:
                    login_button = WebDriverWait(self.driver, 5).until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
                    )
                logging.info(f"로그인 버튼 발견: {selector}")
                break
            except:
                continue
        
        return id_field, pw_field, login_button
    
    def human_like_input(self, element, text, field_name):
        """사람처럼 자연스럽게 입력"""
        logging.info(f"{field_name} 입력 중...")
        
        # 1. 요소로 자연스럽게 이동
        self.ultimate_click(element, f"{field_name} 필드")
        
        # 2. 필드 클리어
        element.clear()
        time.sleep(random.uniform(0.3, 0.8))
        
        # 3. 사람처럼 천천히 타이핑
        for i, char in enumerate(text):
            element.send_keys(char)
            
            # 타이핑 속도 변화 (사람은 일정하지 않음)
            if i % 3 == 0:  # 가끔 더 긴 지연
                delay = random.uniform(0.15, 0.35)
            else:
                delay = random.uniform(0.05, 0.15)
            
            time.sleep(delay)
            
            # 가끔 오타 시뮬레이션 (백스페이스)
            if random.random() < 0.05 and i > 0:  # 5% 확률
                element.send_keys('\b')  # 백스페이스
                time.sleep(random.uniform(0.1, 0.3))
                element.send_keys(char)  # 다시 입력
                time.sleep(random.uniform(0.05, 0.15))
        
        logging.info(f"✅ {field_name} 입력 완료")
    
    def ultimate_click(self, element, element_name):
        """최종 클릭 방식 (모든 방법 시도)"""
        logging.info(f"{element_name} 클릭 시도...")
        
        try:
            # 1. 요소가 보이도록 스크롤
            self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
            time.sleep(random.uniform(0.5, 1.0))
            
            # 2. 마우스를 요소 근처로 이동 시뮬레이션
            location = element.location
            size = element.size
            
            self.driver.execute_script(f"""
                const event = new MouseEvent('mousemove', {{
                    clientX: {location['x'] + size['width']//2},
                    clientY: {location['y'] + size['height']//2},
                    bubbles: true
                }});
                document.dispatchEvent(event);
            """)
            time.sleep(random.uniform(0.2, 0.5))
            
            # 3. ActionChains로 자연스러운 클릭
            try:
                actions = ActionChains(self.driver)
                actions.move_to_element(element).pause(random.uniform(0.1, 0.3)).click().perform()
                logging.info(f"✅ {element_name} ActionChains 클릭 성공")
                return True
            except Exception as e:
                logging.warning(f"ActionChains 클릭 실패: {e}")
            
            # 4. JavaScript 클릭
            try:
                self.driver.execute_script("arguments[0].click();", element)
                logging.info(f"✅ {element_name} JavaScript 클릭 성공")
                return True
            except Exception as e:
                logging.warning(f"JavaScript 클릭 실패: {e}")
            
            # 5. 직접 클릭
            try:
                element.click()
                logging.info(f"✅ {element_name} 직접 클릭 성공")
                return True
            except Exception as e:
                logging.warning(f"직접 클릭 실패: {e}")
            
        except Exception as e:
            logging.error(f"{element_name} 클릭 완전 실패: {e}")
            return False
    
    def verify_login_success(self):
        """로그인 성공 여부 확인"""
        logging.info("로그인 성공 여부 확인 중...")
        
        # 여러 방법으로 로그인 성공 확인
        checks = [
            # URL 변경 확인
            lambda: "/login" not in self.driver.current_url,
            # 특정 요소 존재 확인 (로그인 후에만 나타나는 요소)
            lambda: self.check_logged_in_elements(),
            # 페이지 타이틀 확인
            lambda: "login" not in self.driver.title.lower()
        ]
        
        success_count = 0
        for check in checks:
            try:
                if check():
                    success_count += 1
            except:
                pass
        
        # 3개 중 2개 이상 성공하면 로그인 성공으로 판단
        is_success = success_count >= 2
        
        if is_success:
            logging.info(f"✅ 로그인 성공 확인 ({success_count}/3 체크 통과)")
        else:
            logging.warning(f"⚠️ 로그인 실패 가능성 ({success_count}/3 체크 통과)")
        
        return is_success
    
    def check_logged_in_elements(self):
        """로그인 후에만 나타나는 요소들 확인"""
        logged_in_selectors = [
            ".user-info",
            ".my-page",
            ".logout",
            "[data-testid='user-menu']",
            ".profile",
            ".account"
        ]
        
        for selector in logged_in_selectors:
            try:
                element = self.driver.find_element(By.CSS_SELECTOR, selector)
                if element.is_displayed():
                    return True
            except:
                continue
        
        return False
    
    def close(self):
        """브라우저 종료 및 정리"""
        if self.driver:
            try:
                self.driver.quit()
                logging.info("브라우저 종료 완료")
            except Exception as e:
                logging.warning(f"브라우저 종료 중 오류: {e}")

# 최종 메인 함수
def main_ultimate_stealth():
    """최종 봇 탐지 우회 메인 함수"""
    setup_logging()
    logging.info("="*60)
    logging.info("  🚀 최종 봇 탐지 우회 대한항공 마일리지 좌석 확인")
    logging.info("="*60)
    
    checker = UltimateStealthChecker()
    
    try:
        # 1. 최종 우회 드라이버 초기화
        driver = checker.init_ultimate_stealth_driver()
        
        # 2. 대한항공 메인 페이지 테스트
        if checker.ultimate_page_navigation("https://www.koreanair.com/kr/ko"):
            logging.info("🎉 최종 봇 탐지 우회 성공!")
            
            # 3. 로그인 테스트
            USER_ID = os.getenv("KOREAN_AIR_ID")
            USER_PASSWORD = os.getenv("KOREAN_AIR_PASSWORD")
            
            if USER_ID and USER_PASSWORD:
                if checker.ultimate_korean_air_login(USER_ID, USER_PASSWORD):
                    logging.info("🏆 최종 우회 기법으로 로그인 성공!")
                    logging.info("이제 검색 로직을 추가할 수 있습니다.")
                    
                    # 여기서 기존 검색 로직 추가
                    # check_seat_availability(driver, search_info) 등
                    
                else:
                    logging.error("최종 로그인 실패")
            else:
                logging.error("환경변수에서 로그인 정보를 찾을 수 없습니다")
        else:
            logging.error("대한항공 페이지 접속 실패")
            
    except Exception as e:
        logging.error(f"최종 우회 시도 중 오류: {e}")
    finally:
        checker.close()

if __name__ == "__main__":
    main_ultimate_stealth()