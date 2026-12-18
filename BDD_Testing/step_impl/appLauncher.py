import os
from step_impl.utils.driver import Driver
from getgauge.python import step

@step("Go to the store website")
def gotoStoreWebsite():
    """Go to the store website"""
    URL = os.getenv('APP_ENDPOINT', 'http://localhost:8080')
    if Driver.driver is None:
        Driver.initialize()
    Driver.driver.get(URL)