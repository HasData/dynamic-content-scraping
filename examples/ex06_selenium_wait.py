from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

URL = "https://quotes.toscrape.com/js-delayed/?delay=2000"

options = Options()
options.add_argument("--headless=new")  # the current headless mode, a full Chrome without a window
driver = webdriver.Chrome(options=options)
try:
    driver.get(URL)
    # Wait up to 15 s for the JavaScript to insert the quotes, no fixed sleep.
    WebDriverWait(driver, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, ".quote")))
    quotes = driver.find_elements(By.CSS_SELECTOR, ".quote")
    for quote in quotes[:3]:
        print(quote.find_element(By.CSS_SELECTOR, ".author").text, "-",
              quote.find_element(By.CSS_SELECTOR, ".text").text[:60])
    print(len(quotes), "quotes rendered")
finally:
    driver.quit()
