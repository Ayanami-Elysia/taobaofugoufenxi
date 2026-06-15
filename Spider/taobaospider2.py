import pandas as pd
import os
import time
import urllib.parse
from DrissionPage import ChromiumPage

# 初始化浏览器（只开一次）
drive = ChromiumPage()


def scrape_page(keyword, page):
    """
    抓取淘宝某关键词的指定页
    """
    encoded_keyword = urllib.parse.quote(keyword)
    url = f'https://s.taobao.com/search?page={page}&q={encoded_keyword}&tab=mall'

    print(f"正在抓取: {keyword} - 第 {page} 页")
    drive.get(url)
    btnlist=drive.ele('@class:next-pagination-list')
    btn= btnlist.eles('@tag():button')
    btn[page-1].click()
    time.sleep(2)

    # 检查是否被反爬（出现验证码或登录页）
    if "验证码" in drive.html or "login" in drive.url:
        print("⚠️ 被反爬！请手动验证后按回车继续...")
        input()
        drive.get(url)
        time.sleep(2)

    items = drive.eles('@class:doubleCardWrapperAdapt--mEcC7olq')
    if not items:
        print("⚠️ 未找到商品列表，可能页面结构变化或被拦截")
        return []

    data_list = []
    for item in items:
        try:
            # 商品标题
            title_span = item.ele('@class:title--ASSt27UY ').ele('tag:span', timeout=1)
            title = title_span.text if title_span else '无标题'

            # 价格
            price_wrapper = item.ele('@class:innerPriceWrapper--aAJhHXD4', timeout=1)
            price = price_wrapper.text.replace('\n', '') if price_wrapper else '无价格'

            # 销量
            sales = item.ele('@class:realSales--XZJiepmt', timeout=1)
            sales_text = sales.text if sales else '无销量'

            # 地址
            address = item.ele('@class:procity--wlcT2xH9', timeout=1)
            addr = address.text if address else '无地址'

            # 店铺名
            shop_name = item.ele('@class:shopNameText--DmtlsDKm', timeout=1)
            shop = shop_name.text if shop_name else '无店名'

            # 店铺标签（旗舰店/专卖店等）
            shop_tag = item.ele('@class:shopTagText--wujObz6g', timeout=1)
            tag = shop_tag.text if shop_tag else '无标识'

            # 链接
            link = item.link if hasattr(item, 'link') else ''

            data_list.append({
                '商品名': title,
                '链接地址': link,
                '价格': price,
                '销量': sales_text,
                '地址': addr,
                '店名': shop,
                '店铺标识': tag,
                '类别': keyword
            })

        except Exception as e:
            print(f"解析商品出错: {e}")
            continue

    return data_list


def save_to_csv(data_list, filename='Taobao.csv'):
    df = pd.DataFrame(data_list)
    if df.empty:
        return
    header = not os.path.exists(filename)
    df.to_csv(filename, mode='a+', index=False, header=header, encoding='utf_8_sig')


# === 主程序：遍历关键词 + 分页 ===
keywords = ["华为手机"]  # 可扩展为多个关键词
max_pages = 5  # 每个关键词爬前5页

try:
    for keyword in keywords:
        all_data = []
        for page in range(1, max_pages + 1):
            page_data = scrape_page(keyword, page)
            all_data.extend(page_data)
            print(f"✅ 第 [{page}] 共 {len(all_data)} 条数据\n")

            # 随机延迟，模拟人工
            time.sleep(2 + (page % 3))

        save_to_csv(all_data)
        print(f"✅ 完成关键词 [{keyword}] 共 {len(all_data)} 条数据\n")

finally:
    # 关闭浏览器
    drive.quit()