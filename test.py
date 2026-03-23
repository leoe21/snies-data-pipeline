import requests
from bs4 import BeautifulSoup

url = "https://snies.mineducacion.gov.co/portal/ESTADISTICAS/Bases-consolidadas/"

headers = {
    "User-Agent": "Mozilla/5.0"
}

response = requests.get(url, headers=headers)

soup = BeautifulSoup(response.text, "html.parser")

data = []

for a in soup.find_all("a", href=True):
    
    href = a["href"]
    
    if "articles-" in href:
        
        title = a.get("title", "sin_titulo")
        
        data.append({
            "href": href,
            "title": title
        })

for d in data:
    print(d)
    
print(data)

base_url = "https://snies.mineducacion.gov.co/1778/"

urls = [base_url + link for link in links]

print(urls)