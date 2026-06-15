import pandas as pd
import os
from DrissionPage import ChromiumPage
import time
import urllib.parse

def run(page,title12):
    drive = ChromiumPage()
    encoded_title12 = urllib.parse.quote(title12)
    print(encoded_title12)
    # drive.get('https://s.taobao.com/search?commend=all&ie=utf8&initiative_id=tbindexz_20170306&page=2&preLoadOrigin=https%3A%2F%2Fwww.taobao.com&q=%E5%B0%8F%E7%B1%B3%E5%B9%B3%E6%9D%BF&search_type=item&sourceId=tb.index&spm=a21bo.jianhua%2Fa.search_manual.0&ssid=s5-e&tab=all')
    drive.get('https://s.taobao.com/search?page={}&q={}&tab=mall'.format(page,encoded_title12))
    btnlist=drive.ele('@class:next-pagination-list')
    btn= btnlist.eles('@tag():button')
    btn[0].click()
    time.sleep(2)
    list = drive.eles('@class:doubleCardWrapperAdapt--mEcC7olq')
    titleList=[]
    priceList=[]
    addressList=[]
    numList=[]
    urlList=[]
    shoptagList=[]
    shopnameList=[]
    pplist=[]
    for i in list:
        # 初始化变量，避免未定义错误
        num1 = '无'
        title1 = None
        money = None
        address = None
        name = None

        try:
            title = i.ele('@class:title--ASSt27UY ')
            title1 = title.ele('@tag():span')
            price=i.ele('@class:priceWrapper--dBtPZ2K1')
            price1=price.eles('@tag():div')
            num=price.ele('@class:realSales--XZJiepmt')
            money=i.ele('@class:innerPriceWrapper--aAJhHXD4')
            address=i.ele('@class:procity--wlcT2xH9')
            name = i.ele('@class:shopNameText--DmtlsDKm')
            num1=num.text
    
        except Exception as e:
            print(e)
            pass
        
        # 检查变量是否存在，避免属性访问错误
        if money and address and title1 and name:
            print('销量：'+num1)
            
            # 获取店铺标签
            try:
                tag = i.ele('@class:shopTagText--wujObz6g')
                shoptagList.append(tag.text)
            except Exception as e:
                shoptagList.append('无')
            
            priceList.append(money.text.replace('\n', ''))
            addressList.append(address.text)
            titleList.append(title1.text)
            numList.append(num1)
            urlList.append(i.link)
            pplist.append(title12)
            shopnameList.append(name.text)
        else:
            # 如果关键元素缺失，跳过这条记录
            continue

    df = pd.DataFrame(
        {
            '商品名': titleList,
            '链接地址': urlList,
            '价格': priceList,
            '销量': numList,
            '地址': addressList,
            '店名':shopnameList,
            '店铺标识': shoptagList,
            '类别': pplist,

        }
    )

    if os.path.exists('Taobao.csv'):  # 如果文件存在，不再设置表头
        header = False
    else:  # 否则，设置csv文件表头
        header = True
    df.to_csv('Taobao.csv', mode='a+', index=False, header=header, encoding='utf_8_sig')
    return

arr=["华为手机","华为手机","华为手机","华为手机"]

for j in arr:

    run(1, j)
    time.sleep(3)

# 小米
# 苹果
# run(1, '健身器械')
