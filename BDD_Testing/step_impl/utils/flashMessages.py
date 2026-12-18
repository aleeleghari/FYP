import os
from step_impl.utils.driver import Driver
from selenium.webdriver.common.by import By
from getgauge.python import step

@step("Show a message <message> <linkText>")
def showAMessage(message, linkText):
    """Show a message with linkText"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    
    driver.find_element(By.LINK_TEXT, linkText)
    flashNoticeElement = driver.find_element(By.XPATH, f"//div[@id = 'flash_notice' and text() = '{message}']")
    assert flashNoticeElement.is_displayed(), f"Flash message '{message}' not displayed"
