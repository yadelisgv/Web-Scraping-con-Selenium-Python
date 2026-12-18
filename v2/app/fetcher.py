"""Descarga de páginas con navegador headless, límite de velocidad y reintentos."""
import logging
import os
import random
import time

from . import config

log = logging.getLogger("fetcher")


class FetchError(Exception):
    pass


class RateLimiter:
    """Garantiza un mínimo de segundos entre peticiones (+ jitter). Sustituye a los
    sleep fijos de v1, incluido el sleep que había al recorrer HTML ya descargado."""

    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self._last = 0.0

    def wait(self):
        elapsed = time.monotonic() - self._last
        pause = self.min_interval + random.uniform(0, self.min_interval * 0.25) - elapsed
        if pause > 0:
            time.sleep(pause)
        self._last = time.monotonic()


def with_retries(fn, url, retries, base_delay=2.0, sleep=time.sleep):
    for attempt in range(1, retries + 1):
        try:
            return fn(url)
        except Exception as e:  # noqa: BLE001
            if attempt == retries:
                raise FetchError(f"{url}: {e}") from e
            delay = base_delay * 2 ** (attempt - 1)
            log.warning("fallo %s (intento %d/%d), reintento en %.0fs", url, attempt, retries, delay)
            sleep(delay)


class ChromeFetcher:
    """Un navegador por worker (no por petición HTTP como en v1), en modo headless."""

    COOKIE_BUTTON = '//*[@id="didomi-notice-agree-button"]'

    def __init__(self):
        import undetected_chromedriver as uc
        options = uc.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        self.browser = uc.Chrome(options=options, browser_executable_path=os.getenv("CHROME_PATH"))
        self.browser.set_page_load_timeout(60)
        self.limiter = RateLimiter(config.MIN_SECONDS_BETWEEN_REQUESTS)

    def _get(self, url):
        from selenium.common.exceptions import NoSuchElementException
        self.limiter.wait()
        self.browser.get(url)
        try:
            self.browser.find_element("xpath", self.COOKIE_BUTTON).click()
        except NoSuchElementException:
            pass
        return self.browser.page_source

    def fetch(self, url: str) -> str:
        return with_retries(self._get, url, config.MAX_RETRIES)

    def close(self):
        self.browser.quit()
