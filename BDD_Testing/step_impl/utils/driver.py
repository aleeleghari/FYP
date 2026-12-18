import os

from selenium import webdriver
from selenium.webdriver.chrome.options import Options


class Driver(object):
    driver = None

    @staticmethod
    def initialize():
        """Initialize Chrome WebDriver.

        Selenium 4.6+ resolves a matching chromedriver itself (Selenium
        Manager), so the third-party webdriver-manager package is not needed.
        It used to be imported here without being installed, which made every
        Selenium step module fail to import -- `gauge validate` still passed
        (it reads step text statically) but `gauge run` could not load them.
        Set HEADLESS=1 to run without a visible browser window.
        """
        if Driver.driver is None:
            chrome_options = Options()
            if os.getenv("HEADLESS", "").lower() in ("1", "true", "yes"):
                chrome_options.add_argument("--headless=new")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            Driver.driver = webdriver.Chrome(options=chrome_options)

    @staticmethod
    def quit():
        """Close the WebDriver"""
        if Driver.driver:
            Driver.driver.quit()
            Driver.driver = None
