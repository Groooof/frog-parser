import os
from logging import getLogger
from urllib.parse import urlparse

import requests as r
from tenacity import retry, stop_after_attempt, wait_exponential_jitter

from src.utils import response_handler
from src.wlw.pages import CompaniesPage, CompanyPage, ProductPage

logger = getLogger(__name__)


@response_handler
def get_all():
    companies_page = CompaniesPage(countries="DE", q="oil+and+gas+industry").load()
    pages_count = companies_page.get_pages_count()

    result = []
    for page in range(1, pages_count + 1):
        companies_page.load(page=page)
        companies = companies_page.get_companies_elements()
        for company in companies:
            name = company.get_name()
            url = company.get_url()
            slug = os.path.basename(urlparse(url).path)
            result_item = {"name": name, "slug": slug, "url": url}
            result.append(result_item)
        break

    return result


@retry(stop=stop_after_attempt(5), wait=wait_exponential_jitter(max=5, initial=1), reraise=True)
def get_products(slug: str, page: int = 1):
    logger.info("Получаем список продуктов компании %s (page: %s)", slug, page)
    url = "https://api.visable.io/unified_search/v1/products/search/"
    params = {
        "company_slug": slug,
        "q": "oil and gas industry",
        "platform": "wlw",
        "top_level_domain": "de",
        "site_code": "DE",
        "per_page": "30",
        "page": page,
        "include_non_matching": "true",
        "boost_company_category": "true",
        "history": "false",
    }
    headers = {"Accept-Language": "en", "X-Application-Id": "unified-search-frontend"}
    resp = r.get(url, params=params, headers=headers, timeout=10)
    resp.raise_for_status()
    return resp.json()


@response_handler
def get_one(company_slug: str):
    data = {}

    company_page = CompanyPage()
    company_page.load(company_slug)
    data["company_info"] = company_page.get_company_info()

    products_full = get_products(company_slug)
    pages_count = products_full["paging"]["total_pages"]
    products_slugs = []
    for page in range(1, pages_count + 1):
        products_full = get_products(company_slug, page)
        products = products_full["products"]
        for product in products:
            products_slugs.append(product["slug"])

    products = []
    for product_slug in products_slugs:
        product_page = ProductPage()
        product_page.load(company_slug, product_slug)

        name = product_page.get_name()
        logo_url = product_page.get_logo_url()
        about = product_page.get_about()
        product = {"name": name, "logo_url": logo_url, "about": about}
        products.append(product)

    data["products"] = products
    return data
