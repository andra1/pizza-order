
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time


CHROMEDRIVER_PATH = "/Users/kaushikandra/chromedriver-mac-x64/chromedriver"
PIZZA_URL = "https://www.millyspizzachi.com/"


def build_driver(chromedriver_path=CHROMEDRIVER_PATH):
    """Create and return a configured Chrome WebDriver instance."""
    chrome_options = Options()
    chrome_options.add_argument("--start-maximized")
    chrome_options.add_argument("--disable-notifications")
    service = Service(chromedriver_path)
    return webdriver.Chrome(service=service, options=chrome_options)


def find_order_online_button(driver, timeout=10):
    """Locate a clickable 'Order Online' button using several locator strategies."""
    locators = [
        (By.LINK_TEXT, "Order Online"),
        (By.PARTIAL_LINK_TEXT, "Order"),
        (By.CSS_SELECTOR, "a[href*='order']"),
        (By.XPATH, "//a[contains(., 'Order') or contains(., 'Online')]")
    ]

    last_exception = None
    for locator in locators:
        try:
            return WebDriverWait(driver, timeout).until(EC.element_to_be_clickable(locator))
        except TimeoutException as exc:
            last_exception = exc

    locator_descriptions = ", ".join([f"{by}={value}" for by, value in locators])
    raise TimeoutException(
        f"Could not find a clickable 'Order Online' button using locators: {locator_descriptions}"
    ) from last_exception


def click_west_town_button(driver, timeout=10):
    """Click the 'West Town' button if it becomes clickable within the timeout."""
    locators = [
        (By.LINK_TEXT, "West Town"),
        (By.PARTIAL_LINK_TEXT, "West"),
        (By.XPATH, "//button[contains(., 'West Town')]"),
        (By.XPATH, "//a[contains(., 'West Town')]"),
    ]

    last_exception = None
    for locator in locators:
        try:
            button = WebDriverWait(driver, timeout).until(EC.element_to_be_clickable(locator))
            button.click()
            return
        except TimeoutException as exc:
            last_exception = exc

    locator_descriptions = ", ".join([f"{by}={value}" for by, value in locators])
    raise TimeoutException(
        f"Could not click the 'West Town' button using locators: {locator_descriptions}"
    ) from last_exception


def main():
    driver = build_driver()

    try:
        driver.get(PIZZA_URL)
        print(f"Navigated to {PIZZA_URL}")

        time.sleep(3)

        print("Searching for a clickable 'Order Online' button...")
        try:
            order_button = find_order_online_button(driver)
            order_button.click()
            print("Clicked on 'Order Online' button.")
        except TimeoutException as exc:
            print(f"Failed to locate a clickable 'Order Online' button: {exc}")
            raise

        print("Selecting 'West Town' location...")
        try:
            click_west_town_button(driver)
            print("Clicked on 'West Town' button.")
        except TimeoutException as exc:
            print(f"Failed to click on 'West Town' button: {exc}")
            raise

        time.sleep(5)
    finally:
        driver.quit()


if __name__ == "__main__":
    main()

# Step 4: Additional steps to select pizza options and checkout can be added here
