import os
from step_impl.utils.driver import Driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from getgauge.python import step

@step("Log out the customer")
def logOutTheCustomer():
    """Log out the customer"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    
    option = "Log out"
    try:
        element = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.LINK_TEXT, option))
        )
        element.click()
    except Exception as error:
        print(f"Error logging out: {error}")
        # Driver.quit() (not driver.quit()) so Driver.driver is reset too;
        # otherwise every later step reused a dead browser session.
        Driver.quit()

@step("Clear previous login")
def clear_previous_login():
    """Clear previous login"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    
    option = "Log out"
    try:
        driver.find_element(By.LINK_TEXT, "Log out").click()
    except Exception as error:
        print("No previous logins")

@step("Give an option to Log Out")
def giveAnOptionToLogOut():
    """Give an option to Log Out"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    
    option = "Log out"
    assert driver.find_element(By.LINK_TEXT, "Log out") is not None, "Log out option not found"
