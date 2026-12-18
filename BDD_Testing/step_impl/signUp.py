import os
from step_impl.utils.driver import Driver
from selenium.webdriver.common.by import By
from getgauge.python import step

@step("Sign up as <name> with email <email> and <password>")
def signupAs(customer, email, password):
    """Sign up as customer with email and password"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    
    driver.find_element(By.LINK_TEXT, "Sign up").click()
    form = driver.find_element(By.ID, "new_user")
    form.find_element(By.NAME, "user[username]").send_keys(customer)
    form.find_element(By.NAME, "user[email]").send_keys(email)
    form.find_element(By.NAME, "user[password]").send_keys(password)
    form.find_element(By.NAME, "user[password_confirmation]").send_keys(password)
    form.find_element(By.NAME, "commit").click()

@step("See items available for purchase.")
def seeItemsAvailableForPurchase():
    """See items available for purchase"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    
    products = driver.find_elements(By.CLASS_NAME, "product")
    assert len(products) != 0, "No products found"