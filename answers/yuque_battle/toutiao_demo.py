import requests
import execjs
from urllib.parse import urlencode

headers = {
    "accept": "application/json, text/plain, */*",
    "accept-language": "zh-CN,zh;q=0.9",
    "cache-control": "no-cache",
    "pragma": "no-cache",
    "priority": "u=1, i",
    "referer": "https://www.toutiao.com/?wid=1753408727185",
    "sec-ch-ua": "\"Not;A=Brand\";v=\"99\", \"Google Chrome\";v=\"139\", \"Chromium\";v=\"139\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"Windows\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36"
}
cookies = {
    "tt_webid": "7530833195744642610",
    "ttcid": "7ddaeb4ae85c4ad3a97a1f5a20f3128a13",
    "local_city_cache": "%E9%95%BF%E6%B2%99",
    "_ga": "GA1.1.152252405.1753408751",
    "csrftoken": "d50380b8fd876691377e1784f520d987",
    "s_v_web_id": "verify_mdi6arfb_JhCmehzG_uZlV_4Uni_95YM_SHlmdFBh8evy",
    "gfkadpd": "24,6457",
    "_ga_QEHZPBE5HH": "GS2.1.s1755501167$o10$g1$t1755501179$j48$l0$h0",
    "tt_scid": "IZYk7N4czkWBONK2CXhKEaMTAU9mHQsId8eTpHoGU.x2iaxnzaAU7tS2yjtoKlS2932d",
    "ttwid": "1%7CBXcBsVkKaGJhR8z2otQMXZQ5KyemAE5rZCYmMW7X7Yo%7C1755501182%7C4f426bea4b4347b5a88ccf4f952936fe836cf82bc83a9357735980f36356d1ae"
}
url = "https://www.toutiao.com/api/pc/list/feed"
params = {
    "offset": "0",
    "channel_id": "94349549395",
    "max_behot_time": "0",
    "category": "pc_profile_channel",
    "disable_raw_data": "true",
    "aid": "24",
    "app_name": "toutiao_web",
    "msToken": "rbgPJm26nRNMyXMIjHJoEN2mBaX7RApOkC9YcHYHGSprXqztmiSBt7y7Du9SXXLIrPg3UDzjloBJzp8sSNWZbHPDXzz2qjyc3Dryr0WO07LhQf8qRHyCre0=",
    # "a_bogus": "E68ZMDzkDk2Nvf6d53xLfY3qVll3YM770t9bMDhqbn31rL39HMPu9exoQ77vkoWjis/mIeyjy4hbYpn2rQInM1wfH8iN/2CZs6s0el1Mso0j53iruyRkrzDF-vG-SaBBRk-lrOX0w7lHFbYgAnAJ-7C4bfebYrtswnuYt9/bKf=="
}
url_params = "" + urlencode(params)
ctx = execjs.compile(open('env.js', 'r', encoding='utf-8').read()).call("get_a_bogus", url_params)
params['a_bogus'] = ctx
print(params['a_bogus'])
response = requests.get(url, headers=headers, cookies=cookies, params=params)

print(response.text)
print(response)
