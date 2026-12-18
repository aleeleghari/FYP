import os
from step_impl.utils.driver import Driver
from selenium.webdriver.common.by import By
from getgauge.python import step

@step("Add item <item> to the cart.")
def addItemToCart(item):
    """Add item to the cart"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    
    driver.find_element(By.LINK_TEXT, item).click()
    driver.find_element(By.LINK_TEXT, "Add to Card").click()

@step("Checkout now")
def checkoutNow():
    """Checkout now"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    
    driver.find_element(By.XPATH, "//input[@value='Checkout Now!']").click()

@step("Cart now contains <itemCount> number of items")
def cartNowContains(itemCount):
    """Cart now contains itemCount number of items"""
    driver = Driver.driver
    if driver is None:
        Driver.initialize()
        driver = Driver.driver
    
    products = driver.find_elements(By.XPATH, "//table/tbody/tr")
    numberOfItems = int(itemCount)
    assert numberOfItems == len(products) - 2, f"Expected {numberOfItems} items but found {len(products) - 2}"