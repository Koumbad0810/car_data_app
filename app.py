import streamlit as st
import pandas as pd
import sqlite3
from requests import get
from bs4 import BeautifulSoup as bs
import matplotlib.pyplot as plt


st.markdown("<h1 style='text-align: center; color: #1b3a6b;'>CARS DATA APP</h1>", unsafe_allow_html=True)

st.markdown("""
This app allows you to scrape, download and visualize data on cars for sale in Senegal.
* **Python libraries:** pandas, streamlit, requests, bs4, sqlite3, matplotlib
* **Data sources:** [Dakar-Auto](https://dakar-auto.com/senegal/voitures-4) and [Gaaraas](https://www.gaaraas.com/fr/users/dakar-auto)
""")

# links of the evaluation forms
KOBO_LINK = 'https://ee.kobotoolbox.org/x/NWvdjDCw'
GOOGLE_FORM_LINK = 'https://docs.google.com/forms/d/e/1FAIpQLSf7THNcZSVHfLxrghrtceu7ny1H-WJl9Mr6LpAUe7jiCg2fNA/viewform'

# database
conn = sqlite3.connect('data/cars_data.db', check_same_thread=False)
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS Dakar_auto_app(brand, model, year, condition, price, mileage, transmission, fuel, owner, image_url, category)''')
c.execute('''CREATE TABLE IF NOT EXISTS Gaaraas_app(brand, model, year, price, mileage, gearbox, region)''')
conn.commit()

headers = {'User-Agent': 'Mozilla/5.0'}


# keep only the digits ('5 500 000 F CFA' -> 5500000)
def only_digits(text):
    digits = ''
    for ch in str(text):
        if ch.isdigit():
            digits = digits + ch
    if digits == '':
        return None
    return int(digits)


# scrape Dakar-Auto
def scrape_dakar_auto(nb_pages):
    data = []
    for index_page in range(1, nb_pages + 1):
        url = f'https://dakar-auto.com/senegal/voitures-4?&page={index_page}'
        soup = bs(get(url, headers=headers).content, 'html.parser')
        containers = soup.find_all('div', class_='listings-cards__list-item')
        for container in containers:
            try:
                title = container.find('h2', class_='listing-card__header__title').text.strip().split()
                category_tag = container.find('h4', class_='listing-card__header__category')
                condition = category_tag.find('small').text.strip()
                mileage = None
                transmission = None
                fuel = None
                for info in container.find_all('li', class_='listing-card__attribute'):
                    text = info.text.strip()
                    if 'km' in text:
                        mileage = only_digits(text)
                    elif text == 'Automatique' or text == 'Manuelle':
                        transmission = text
                    elif 'Ref' not in text:
                        fuel = text
                image_url = container.find('img', class_='img-fluid')['src']
                if image_url.startswith('/'):
                    image_url = 'https://dakar-auto.com' + image_url
                dic = {
                    'brand': title[0],
                    'model': ' '.join(title[1:-1]),
                    'year': title[-1],
                    'condition': condition,
                    'price': only_digits(container.find('h3', class_='listing-card__header__price').text),
                    'mileage': mileage,
                    'transmission': transmission,
                    'fuel': fuel,
                    'owner': container.find('p', class_='time-author').find('a').text.replace('Par', '').strip(),
                    'image_url': image_url,
                    'category': category_tag.text.replace(condition, '').strip()
                }
                data.append(dic)
            except:
                pass
    return pd.DataFrame(data)


# scrape Gaaraas (the region is on the page of each car)
def scrape_gaaraas(nb_pages):
    data = []
    for index_page in range(1, nb_pages + 1):
        url = f'https://www.gaaraas.com/fr/users/dakar-auto?page={index_page}'
        soup = bs(get(url, headers=headers).content, 'html.parser')
        containers = soup.find_all('a', class_='common-ad-card')
        if len(containers) == 0:
            break
        for container in containers:
            try:
                title = container.find('div', class_='specification-section').find('h4').text.split()
                url_car = 'https://www.gaaraas.com' + container['href']
                soup_car = bs(get(url_car, headers=headers).content, 'html.parser')
                region = soup_car.find('div', class_='ad-title').find('a').find('span').text.strip()
                dic = {
                    'brand': title[1],
                    'model': ' '.join(title[2:]),
                    'year': title[0],
                    'price': only_digits(container.find('span', class_='price').text),
                    'mileage': only_digits(container.find('div', class_='ad-vehicle-mileage').text),
                    'gearbox': container.find('div', class_='transmission').text.strip(),
                    'region': region
                }
                data.append(dic)
            except:
                pass
    return pd.DataFrame(data)


# display a dataframe with its dimension (like in class)
def load_(dataframe, title, key):
    if st.button(title, key):
        st.subheader('Display data dimension')
        st.write('Data dimension: ' + str(dataframe.shape[0]) + ' rows and ' + str(dataframe.shape[1]) + ' columns.')
        st.dataframe(dataframe)


st.markdown('''<style> .stButton>button {
    font-size: 14px;
    height: 3em;
    width: 25em;
}</style>''', unsafe_allow_html=True)


# menu
menu = st.sidebar.selectbox('Menu', ['Scrape data', 'Download raw data (Web Scraper)', 'Dashboard (cleaned data)', 'Database', 'Evaluate the app'])


# 1. SCRAPE DATA
if menu == 'Scrape data':
    st.subheader('Scrape data on several pages')
    source = st.selectbox('Choose the website', ['Dakar-Auto', 'Gaaraas'])
    if source == 'Dakar-Auto':
        nb_pages = st.number_input('Number of pages', min_value=1, max_value=2780, value=2)
    else:
        nb_pages = st.number_input('Number of pages', min_value=1, max_value=100, value=2)
    if st.button('Start scraping'):
        with st.spinner('Scraping in progress...'):
            if source == 'Dakar-Auto':
                df = scrape_dakar_auto(nb_pages)
                table = 'Dakar_auto_app'
            else:
                df = scrape_gaaraas(nb_pages)
                table = 'Gaaraas_app'
        if df.shape[0] == 0:
            st.warning('No data was found. Try again later.')
        else:
            # store the data in the database
            df.to_sql(table, conn, index=False, if_exists='append')
            st.success(str(df.shape[0]) + ' cars scraped and stored in the table ' + table + ' of the database.')
            st.write('Data dimension: ' + str(df.shape[0]) + ' rows and ' + str(df.shape[1]) + ' columns.')
            st.dataframe(df)
            st.download_button('Download the scraped data (CSV)', df.to_csv(index=False), file_name=source + '_scraped.csv')


# 2. DOWNLOAD RAW DATA
if menu == 'Download raw data (Web Scraper)':
    st.subheader('Raw data (not cleaned) scraped with Web Scraper')
    df_dakar_raw = pd.read_csv('data/dakar_auto_raw.csv')
    df_gaaraas_raw = pd.read_csv('data/gaaraas_raw.csv')
    load_(df_dakar_raw, 'Dakar-Auto raw data', '1')
    st.download_button('Download Dakar-Auto raw data (CSV)', df_dakar_raw.to_csv(index=False), file_name='dakar_auto_raw.csv')
    load_(df_gaaraas_raw, 'Gaaraas raw data', '2')
    st.download_button('Download Gaaraas raw data (CSV)', df_gaaraas_raw.to_csv(index=False), file_name='gaaraas_raw.csv')


# 3. DASHBOARD
if menu == 'Dashboard (cleaned data)':
    st.subheader('Dashboard of the cleaned data (scraped with Selenium)')
    source = st.selectbox('Choose the data', ['Dakar-Auto', 'Gaaraas'])
    if source == 'Dakar-Auto':
        df = pd.read_csv('data/dakar_auto_clean.csv')
    else:
        df = pd.read_csv('data/gaaraas_clean.csv')

    brands = ['All'] + sorted(df['brand'].unique().tolist())
    brand = st.selectbox('Filter by brand', brands)
    if brand != 'All':
        df = df[df['brand'] == brand]

    col1, col2, col3 = st.columns(3)
    col1.metric('Number of cars', df.shape[0])
    col2.metric('Median price (F CFA)', f"{int(df['price'].median()):,}".replace(',', ' '))
    col3.metric('Median mileage (km)', f"{int(df['mileage'].median()):,}".replace(',', ' '))

    st.markdown('**Top 10 brands**')
    st.bar_chart(df['brand'].value_counts().head(10))

    st.markdown('**Median price by brand (top 10 brands)**')
    top_brands = df['brand'].value_counts().head(10).index
    st.bar_chart(df[df['brand'].isin(top_brands)].groupby('brand')['price'].median())

    st.markdown('**Median price by year**')
    st.line_chart(df.groupby('year')['price'].median())

    st.markdown('**Distribution of the price (without the 1% most expensive cars)**')
    fig, ax = plt.subplots()
    ax.hist(df[df['price'] <= df['price'].quantile(0.99)]['price'], bins=30, color='#1b3a6b')
    ax.set_xlabel('Price (F CFA)')
    ax.set_ylabel('Number of cars')
    st.pyplot(fig)

    if source == 'Dakar-Auto':
        col1, col2 = st.columns(2)
        col1.markdown('**Fuel type**')
        col1.bar_chart(df['fuel'].value_counts())
        col2.markdown('**Transmission**')
        col2.bar_chart(df['transmission'].value_counts())
        col1, col2 = st.columns(2)
        col1.markdown('**Condition**')
        col1.bar_chart(df['condition'].value_counts())
        col2.markdown('**Category**')
        col2.bar_chart(df['category'].value_counts())
    else:
        col1, col2 = st.columns(2)
        col1.markdown('**Gearbox type**')
        col1.bar_chart(df['gearbox'].value_counts())
        col2.markdown('**Region of sale**')
        col2.bar_chart(df['region'].value_counts())

    load_(df, 'Show the cleaned data', '3')


# 4. DATABASE
if menu == 'Database':
    st.subheader('SQL database (SQLite)')
    st.write('The data scraped in the app is stored in the database data/cars_data.db (one table per source).')
    for table in ['Dakar_auto_app', 'Gaaraas_app']:
        df_table = pd.read_sql_query(f'SELECT * FROM {table}', conn)
        st.markdown(f'**Table {table}:** {df_table.shape[0]} rows')
        st.dataframe(df_table.tail(10))


# 5. EVALUATE
if menu == 'Evaluate the app':
    st.subheader('Evaluate the application')
    st.write('Please give your feedback with one of the two forms:')
    st.link_button('Kobo form', KOBO_LINK)
    st.link_button('Google Forms', GOOGLE_FORM_LINK)
