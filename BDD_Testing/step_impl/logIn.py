import os
from step_impl.utils.driver import Driver
from selenium.webdriver.common.by import By
from getgauge.python import step

@step("Give an option to Log In")
def giveAnOptionToLogIn():
    """Give an option to Log In"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    driver.find_element(By.LINK_TEXT, "Log in")

@step("Show the log in status for user <name>")
def showTheLogInStatusForUser(name):
    """Show the log in status for user"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    authenticatedInfo = driver.find_element(By.ID, "auth")
    authenticatedInfo.is_displayed()
    assert "Welcome " + name + "! Not you?" in authenticatedInfo.text, "Login status not found"

@step("Login as name <name> and <password>")
def loginAsNameWithPassword(name, password):
    """Login as name with password"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    driver.find_element(By.LINK_TEXT, "Log in").click()
    driver.find_element(By.NAME, "login").send_keys(name)
    driver.find_element(By.NAME, "password").send_keys(password)
    driver.find_element(By.NAME, "commit").click()