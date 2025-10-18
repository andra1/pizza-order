
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time

# Configure Chrome options
chrome_options = Options()
chrome_options.add_argument("--start-maximized")  # open browser in full screen
chrome_options.add_argument("--disable-notifications")

# Path to your ChromeDriver (update this if needed)
service = Service("/Users/kaushikandra/chromedriver-mac-x64/chromedriver")

# Initialize driver
driver = webdriver.Chrome(service=service, options=chrome_options)


PIZZA_URL = "https://www.millyspizzachi.com/"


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

try:
    # Step 1: Go to the website
    driver.get(PIZZA_URL)  # replace with exact URL
    print(f"Navigated to {PIZZA_URL}")

    # Step 2: Wait for the page to load
    time.sleep(3)

    # Step 3: Find and click the "Order Now" button
    print("Searching for a clickable 'Order Online' button...")
    try:
        order_button = find_order_online_button(driver)
        order_button.click()
        print("Clicked on 'Order Online' button.")
    except TimeoutException as exc:
        print(f"Failed to locate a clickable 'Order Online' button: {exc}")
        raise

    # Optional: wait to see what happens
    time.sleep(5)

finally:
    # Close browser
    driver.quit()

# Step 4: Additional steps to select pizza options and checkout can be added here


