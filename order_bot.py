
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
import time

# Configure Chrome options
chrome_options = Options()
chrome_options.add_argument("--start-maximized")  # open browser in full screen
chrome_options.add_argument("--disable-notifications")

# Path to your ChromeDriver (update this if needed)
service = Service("/Users/kaushikandra/chromedriver-mac-x64/chromedriver")

# Initialize driver
driver = webdriver.Chrome(service=service, options=chrome_options)

#

PIZZA_URL="https://www.millyspizzachi.com/"

try:
    # Step 1: Go to the website
    driver.get(PIZZA_URL)  # replace with exact URL
    print(f"Navigated to {PIZZA_URL}")

    # Step 2: Wait for the page to load
    time.sleep(3)

    # Step 3: Find and click the "Order Now" button
    order_button = driver.find_element(By.LINK_TEXT, "Order Online")
    order_button.click()
    print("Clicked on 'Order Online' button.")

    # Optional: wait to see what happens
    time.sleep(5)

finally:
    # Close browser
    driver.quit()

# Step 4: Additional steps to select pizza options and checkout can be added here


