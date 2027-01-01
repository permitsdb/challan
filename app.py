"""Jharkhand Mineral ePass Challan Receipt Generator - Streamlit web app.

Run with:  streamlit run app.py
Deploy free on Streamlit Community Cloud (share.streamlit.io).
"""

import base64
import io
import os
import random

import qrcode
import streamlit as st

# -------- CAPTCHA --------

def fetch_captcha_value(session):
    r = session.get(VERIFY_URL, headers=HEADERS)
    soup = BeautifulSoup(r.text, "html.parser")
    img = soup.find("img", {"id": "imgCaptcha"})
    if not img:
        raise Exception("Captcha image not found")
    src = img["src"]
    captcha = parse_qs(urlparse(src).query).get("Val", [""])[0]
    return captcha, soup


# -------- HIDDEN FIELDS --------

def get_hidden_fields(soup):
    data = {}
    for tag in soup.find_all("input"):
        name = tag.get("name")
        if name:
            data[name] = tag.get("value", "")
    return data


# -------- SCRAPER --------

def scrape_data(challan):
    session = requests.Session()
    captcha, soup = fetch_captcha_value(session)
    hidden = get_hidden_fields(soup)
    payload = {
        **hidden,
        "txtPassNo": challan,
        "txtCaptcha": captcha,
        "btnSearch": "Search"
    }
    r = session.post(VERIFY_URL, data=payload, headers=HEADERS)
    soup = BeautifulSoup(r.text, "html.parser")

    def get(tag_id):
        tag = soup.find(id=tag_id)
        return tag.text.strip() if tag else ""

    data = {
        "pass_no":   get("lblchallanno"),
        "consigner": get("lblconsigneename"),
        "location":  get("lbllocation"),
        "quantity":  get("lblquantity"),
        "vehicle":   get("lblvehicleno"),
        "date":      get("lblchallandate"),
        "validity":  get("lblPassValidity")
    }

    print("\n--- Scraped Data ---")
    for k, v in data.items():
        print(f"  {k}: '{v}'")
    print("--------------------\n")

    return data



# -------- WEB HELPERS (replace file output with in-memory data URIs) --------

def qty_number(q):
    m = re.search(r"\d+\.?\d*", q)
    return float(m.group()) if m else 0


def split_datetime(dt):
    dt = dt.strip()
    if not dt:
        return "", ""
    time_match = re.search(r"\d{1,2}:\d{2}(:\d{2})?\s*(AM|PM|am|pm)?", dt)
    if time_match:
        time_part = time_match.group().strip()
        date_part = dt[:time_match.start()].strip()
        return date_part, time_part
    return dt, ""


def create_qr_datauri(data, purchaser):
    """Same QR payload as before, but returned as a base64 data URI
    so it works in a browser with no files on disk."""
    qty = f"{qty_number(data['quantity']):.3f}"
    text = "|".join([
        data["pass_no"],
        data["consigner"],
        data["location"],
        purchaser,
        qty,
        data["vehicle"],
        data["date"]
    ])
    img = qrcode.make(text)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"data:image/png;base64,{b64}"


def get_watermark_bg():
    """Inline watermark.png as base64 if present in the app folder, else no watermark."""
    for name in ("watermark.png", "watermark-1.png"):
        if os.path.exists(name):
            b64 = base64.b64encode(open(name, "rb").read()).decode()
            return f"url('data:image/png;base64,{b64}')"
    return "none"

def generate_page(data, purchaser, delivery, distance):
    qty   = qty_number(data["quantity"])
    total = round(qty * 20, 2)
    dispatch_date, dispatch_time = split_datetime(data["date"])

    print(f"  Parsed date : '{dispatch_date}'")
    print(f"  Parsed time : '{dispatch_time}'")

    qr_file = create_qr_datauri(data, purchaser)
    watermark_bg = get_watermark_bg()

    pass_no   = data["pass_no"]
    consigner = data["consigner"]
    location  = data["location"]
    vehicle   = data["vehicle"]
    validity  = data["validity"]

    watermark_content = "".join(
        f"<div>{pass_no}  {dispatch_date}  {vehicle}  {qty:.3f}</div>"
        f"<div>{dispatch_date} {dispatch_time}</div>"
        for _ in range(100)
    )

    ticker_content = ("0620420931|" + f"{pass_no}|{dispatch_date} {dispatch_time}|{qty:.3f}|") * 30

    col_top_line    = '<div style="position:absolute;top:10px;left:0;right:0;height:1.5px;background:#000;z-index:10;"></div>'
    col_bottom_line = '<div style="position:absolute;bottom:0.2cm;left:0;right:0;height:1.5px;background:#000;z-index:10;"></div>'

    cut_row_html = """
        <div style="flex-shrink:0;height:18px;display:flex;align-items:center;padding:0 4px;position:relative;z-index:10;">
          <span style="font-size:16px;line-height:1;transform:scaleX(3) scaleY(1);display:inline-block;margin-left:18px;">&#9986;</span>
          <svg style="flex:1;height:4px;margin-left:4px;" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
            <line x1="0" y1="2" x2="100%" y2="2" stroke="#000" stroke-width="2" stroke-dasharray="6,3"/>
          </svg>
        </div>"""

    html = f"""
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}

  body {{
    background: #ccc;
    display: flex;
    justify-content: center;
    align-items: flex-start;
    min-height: 100vh;
    padding: 20px;
    font-family: Arial, sans-serif;
    font-size: 10px;
  }}

  @media print {{
    @page {{
      size: A4 portrait;
      margin: 0;
    }}
    body {{
      background: #fff;
      padding: 0;
      margin: 0;
      display: block;
    }}
    .page {{
      width: 210mm;
      height: 297mm;
      transform: none;
      margin: 0;
      padding: 0;
      overflow: hidden;
    }}
    .url-bar {{
      display: none;
    }}
  }}

  .page {{
    width: 900px;
    height: 1250px;
    background: #fff;
    position: relative;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}

  .url-bar {{
    width: 100%;
    text-align: center;
    font-size: 9px;
    color: #333;
    padding: 3px 6px;
    border-bottom: 1px solid #ddd;
    height: 20px;
    line-height: 14px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    flex-shrink: 0;
  }}

  .sheet-area {{
    flex: 1;
    display: flex;
    flex-direction: column;
    padding: 20px 34px 196px 34px;
  }}

  .big-rect {{
    flex: 1;
    border: 2px solid #000;
    display: flex;
    flex-direction: row;
    overflow: hidden;
    background: #fff;
    position: relative;
    background-image: {watermark_bg};
    background-size: cover;
    background-repeat: repeat;
    background-position: center;
  }}

  .col {{
    flex: 1;
    display: flex;
    flex-direction: column;
    position: relative;
  }}

  .vertical-cut {{
    width: 28px;
    flex-shrink: 0;
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    border-left: 2px solid #000;
    border-right: 2px solid #000;
  }}

  .scissors-v {{
    position: absolute;
    font-size: 16px;
    left: 50%;
    transform: translateX(-50%) rotate(-90deg) scaleX(3) scaleY(1);
    background: #fff;
    z-index: 2;
    line-height: 1;
    padding: 1px 0;
  }}

  .scissors-v.bottom {{ bottom: 16px; }}

  .section-upper {{
    flex: 0 0 830px;
    position: relative;
    overflow: hidden;
    margin-bottom: -12px;
  }}

  .h-divider {{
    height: 0px;
    background: #000;
    flex-shrink: 0;
  }}

  .section-lower {{
    flex: 0 0 180px;
    position: relative;
    overflow: hidden;
    margin-top: -13px;
  }}

  .box-inner-wrap {{
    position: absolute;
    top: 20px; left: 5px; right: 5px; bottom: 19px;
    border: 1.5px solid #000;
  }}

  .upper-content {{
    position: absolute;
    top: 0; left: 0; right: 0; bottom: 0;
    z-index: 1;
    padding: 8px 10px 8px 10px;
    font-family: "Times New Roman", Times, serif;
    font-size: 9.5px;
    line-height: 1.4;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}

  .u-title {{
    text-align: center;
    font-size: 17px;
    font-weight: normal;
    font-family: "Times New Roman", Times, serif;
    line-height: 1.3;
  }}

  .u-bold-center {{
    text-align: center;
    font-weight: bold;
    font-size: 11px;
    line-height: 1.4;
  }}

  .u-center {{ text-align: center; font-size: 9.5px; }}

  .u-small-center {{
    text-align: center;
    font-size: 9px;
    line-height: 1.35;
  }}

  .u-normal {{ font-size: 9.5px; line-height: 1.4; }}

  .u-serial-row {{
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    font-size: 9.5px;
    margin-top: 5px;
  }}

  .u-date-block {{
    text-align: right;
    font-size: 9.5px;
    min-width: 100px;
  }}

  .u-field-row {{
    display: flex;
    flex-direction: row;
    align-items: flex-start;
    width: 100%;
  }}

  .u-label     {{ font-size: 9.5px; flex-shrink: 0; line-height: 1.4; }}
  .u-field-val {{ font-size: 9.5px; flex-shrink: 0; line-height: 1.4; }}

  .u-field-val1 {{
    font-size: 9.5px;
    flex-shrink: 0;
    line-height: 1.4;
    text-align: center;
  }}

  .u-dash-line {{
    border-bottom: 1px dashed #000;
    width: 100%;
    margin-top: 1px;
  }}

  .u-row {{
    display: flex;
    flex-direction: row;
    align-items: flex-start;
    width: 100%;
    font-size: 9.5px;
  }}

  .u-full-dash {{
    border-bottom: 1.5px dashed #000;
    width: 100%;
  }}

  .lower-content {{
    position: absolute;
    top: 0; left: 0; right: 0; bottom: 0;
    z-index: 1;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    padding: 4px 5px;
  }}

  .lower-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 8px;
    font-family: "Times New Roman", Times, serif;
    flex-shrink: 0;
  }}

  .lower-table th, .lower-table td {{
    border: 1.8px solid #000;
    padding: 2px 3px;
    vertical-align: top;
    font-weight: normal;
    line-height: 1.3;
  }}

  .lower-table .title-row th {{
    text-align: center;
    font-weight: bold;
    font-size: 8.5px;
    padding: 2px;
  }}

  .lower-table .empty-row td {{ height: 18px; }}

  .lower-notes {{
    margin-top: 4px;
    font-size: 8px;
    font-family: "Times New Roman", Times, serif;
    line-height: 1.4;
    flex-shrink: 0;
  }}

  .lower-notes .note1 {{ text-indent: 0; }}
  .lower-notes .note2 {{ text-indent: 36px; margin-top: 1px; }}

  .lower-underline {{
    margin-top: 2px;
    border-bottom: 1.5px solid #000;
    width: 90%;
  }}

  .qr-box {{
    position: absolute;
    top: 5px;
    left: 17px;
    width: 80px;
    height: 80px;
    background: #fff;
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 5;
  }}

  .qr-box img {{
    width: 110%;
    height: 110%;
    object-fit: contain;
  }}

</style>
<div class="page">

  <div class="url-bar">
    https://mineralsportal.jharkhand.gov.in/portal/epass/ePassDealerFormD.aspx?iSY5RFSnLZ0WXdF1H2UhEImUGDAxwvxR01yko&hellip;
  </div>

  <div class="sheet-area">
    <div class="big-rect">

      <div style="
          position:absolute;
          top:0;left:0;right:0;
          height:12px;
          z-index:10;
          overflow:hidden;
          white-space:nowrap;
          font-family:'Times New Roman',Times,serif;
          font-weight:normal;
          font-size:7px;
          color:#000;
          background:#fff;
          line-height:12px;
          padding-left:2px;
        ">{ticker_content}</div>

      <!-- LEFT COLUMN -->
      <div class="col" style="position:relative;">
        {col_top_line}
        {col_bottom_line}
        <div style="
          position:absolute;
          top:0;left:3px;right:0;bottom:0;
          z-index:2;
          pointer-events:none;
          overflow:hidden;
          font-family:'Times New Roman',Times,serif;
          font-weight:bold;
          font-size:17px;
          color:rgba(0,0,0,0.10);
          line-height:1.55;
          white-space:nowrap;
          user-select:none;
          padding:4px 2px;
        ">{watermark_content}</div>

        <div class="section-upper">
          <div class="box-inner-wrap">
            <div class="upper-content">
              <div class="qr-box">
                <img src="{qr_file}" alt="QR Code">
              </div>
              <div class="u-title">Destination Copy</div>
              <div class="u-bold-center" style="line-height:1;font-size:13px;">TRANSPORT CHALLAN<br>FORM &quot;D&quot;</div>
              <div class="u-center">[Rules 9]</div>
              <div class="u-small-center">(See section 23-C of Mines &amp; Minerals (Development &amp; Regulation) Act. 1957)</div>
              <div class="u-normal">ORIGINAL (NOT TRANSFERABLE)</div>

              <div class="u-serial-row">
                <div>Serial Number : <strong>{pass_no}</strong></div>
                <div style="display:flex;flex-direction:row;align-items:flex-end;font-size:9.5px;">
                  <span style="white-space:nowrap;flex-shrink:0;">Date :&nbsp;</span>
                  <div style="min-width:60px;margin-left:10px;">
                    <div style="text-align:left;white-space:nowrap;">{dispatch_date}</div>
                    <div class="u-dash-line"></div>
                  </div>
                </div>
              </div>

              <div class="u-bold-center">Transportation for Inter State/Intra State</div>
              <div class="u-normal">(To be filled by the Dealer before transport of mineral)</div>

              <div class="u-field-row">
                <div class="u-label" style="width:50%;flex-shrink:0">1. Name and Address of the Dealer</div>
                <div class="u-field-val" style="flex:1">&nbsp;&nbsp;{consigner}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row">
                <div class="u-label" style="width:50%;flex-shrink:0">2. Details of the Dealer&apos;s Permit</div>
                <div class="u-field-val" style="flex:1">{location}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row">
                <div class="u-label" style="width:50%;flex-shrink:0">3. Name of the Mineral/Grade</div>
                <div class="u-field-val" style="flex:1"><strong>STONE Stone Metal </strong></div>
              </div>

              <div class="u-normal">4. Name and address of the purchaser to whim mineral has been sold and to be supplied</div>
              <div class="u-field-val" style="
                display:block;
                width:100%;
                box-sizing:border-box;
                white-space: normal;
                font-size:8.8px;
                word-break: break-word;
                overflow-wrap: anywhere;
                line-height:1.15;
              ">
              {purchaser}
              <div class="u-dash-line"></div>
              </div>

              <div class="u-field-row">
                <div style="width:28%;flex-shrink:0">5. Quantity (in<br>Cft)</div>
                <div class="u-field-val" style="width:16%;flex-shrink:0;text-align:center;">{qty:.3f}<div class="u-dash-line"></div></div>
                <div style="width:22%;flex-shrink:0;padding-left:4px">Vehicle No.</div>
                <div class="u-field-val" style="flex:1;text-align:center;">{vehicle}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row" style="align-items:flex-end;">
                <div style="width:44%;flex-shrink:0;line-height:1.3">6. Sale Price as mentioned in<br>INVOICE (Submitted to Sales<br>Tax Department) per MT/CFT/M3</div>
                <div style="width:10%;flex-shrink:0;font-size:9.5px;">
                  20.00<br><br>
                  <div class="u-dash-line"></div>
                </div>
                <div style="width:13%;flex-shrink:0;padding-left:3px;line-height:1.3;font-size:9.5px;text-align:center;">Total<br>Sale<br>Price</div>
                <div style="flex:1;font-size:9.5px;text-align:center;">
                  {total}<br><br>
                  <div class="u-dash-line"></div>
                </div>
              </div>

              <div class="u-field-row">
                <div style="width:32%;flex-shrink:0">7. Rate of Royalty</div>
                <div class="u-field-val" style="width:18%;flex-shrink:0">NA<br><br><div class="u-dash-line"></div></div>
                <div style="width:20%;flex-shrink:0;padding-left:3px">Royalty<br>Amount</div>
                <div class="u-field-val" style="flex:1">NA<br><br><div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row">
                <div style="width:44%;flex-shrink:0">8. Name and address of Vehicle<br>owners</div>
                <div class="u-field-val" style="flex:1;text-align:center;">NA<div class="u-dash-line"></div></div>
              </div>

              <div>
                <br>
                <div class="u-normal">9. Name and address of the Driver in case the minerals is to be transported by Road</div>
                <div style="font-size:9.5px;margin-top:-10px;"><br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;NA&nbsp;<div style="border-bottom:1px dashed #000;width:calc(100% + 20px);margin-left:-10px;"></div></div>
              </div>

              <div style="font-size:9.5px;">
                <div style="display:flex;flex-direction:row;align-items:flex-end;">
                  <div style="width:50%;flex-shrink:0;">
                    <div>10. Place of delivery of</div>
                    <div>Mineral</div>
                    <div style="display:inline-block; padding-left:22px; width:260px;">
                      <div style="width:auto; height: auto; margin-left: 73px;margin-top: -18px;">
                        <div style="
                          margin-bottom:4px;
                          width:100%;
                          white-space: normal;
                          word-wrap: break-word;
                          overflow-wrap: break-word;
                          line-height:1.2;
                        ">
                          {delivery}
                        </div>
                        <div style="border-bottom:1px dashed #000; width:100%;"></div>
                      </div>
                    </div>
                  </div>
                  <div style="flex:1;padding-left:4px;display:flex;flex-direction:column;align-items:flex-end;margin-top:0px;">
                    <div style="display:flex;flex-direction:row;align-items:flex-start;">
                      <div style="flex-shrink:0;padding-right:3px;">Route</div>
                      <div style="flex-shrink:0;">
                        Direct to Destination<br>by Road<br>&nbsp;<br>&nbsp;
                        <div style="border-bottom:1px dashed #000;width:100%;margin-top:-23px;"></div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div class="u-field-row">
                <div style="width:32%;flex-shrink:0">Distance in (K.M.)</div>
                <div class="u-field-val" style="width:40%;margin-left:-23px">{distance}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row" style="align-items:flex-end;">
                <div style="width:36%;flex-shrink:0">11. Date of dispatch of<br>Mineral</div>
                <div style="width:24%;flex-shrink:0">{dispatch_date}<div class="u-dash-line"></div></div>
                <div style="width:10%;flex-shrink:0">Time</div>
                <div style="flex:1">{dispatch_time}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-normal">I/We here by declare that the above statements are correct and complete to the best of my/our Knowledge and belief.</div>

              <div class="u-field-row" style="justify-content:space-between">
                <div>Seal of Competent Officer</div>
                <div>Signature Of Dealer</div>
              </div>

              <div class="u-field-row" style="align-items:flex-end">
                <div style="flex-shrink:0;line-height:1.4">Challan Valid<br>Upto</div>
                <div class="u-field-val1" style="flex:1;margin-left:4px">{validity}<div class="u-dash-line"></div></div>
                <div style="flex-shrink:0;padding:0 4px">Printed on</div>
                <div class="u-field-val1" style="flex:1">{dispatch_date} {dispatch_time}<div class="u-dash-line"></div></div>
              </div>

            </div>
          </div>
        </div>

        {cut_row_html}

        <div class="h-divider"></div>

        <div class="section-lower">
          <div class="box-inner-wrap">
            <div class="lower-content">
              <table class="lower-table" style="margin-top:14px;">
                <tr class="title-row">
                  <th colspan="4">RESULT OF CHECKING IN ROUTE</th>
                </tr>
                <tr>
                  <td style="width:32%">Designation and Head Quaters of the authority by whom the transport of the mineral was checked.</td>
                  <td style="width:16%">Description of mineral</td>
                  <td style="width:22%">Quantity of the Mineral actually transported</td>
                  <td style="width:30%">Dated signature of the authority mentioned in column-1 and place of checking.</td>
                </tr>
                <tr class="empty-row">
                  <td></td><td></td><td></td><td></td>
                </tr>
              </table>
              <div class="lower-notes">
                <div class="note1" style="padding-left:12px;">Note- (1) Separate form should be used for each consignment</div>
                <div class="note2">(2) (a) In case of transport accross or byond check post a copy of the from should accompany the consignment.</div>
              </div>
            </div>
          </div>
        </div>

      </div>

      <!-- VERTICAL CENTER CUT -->
      <div class="vertical-cut">
        <svg style="position:absolute;top:280px;left:50%;transform:translateX(-50%);width:2px;height:calc(100% - 280px);" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
          <line x1="1" y1="0" x2="1" y2="100%" stroke="#000" stroke-width="2" stroke-dasharray="6,3"/>
        </svg>
        <span class="scissors-v bottom">&#9986;</span>
      </div>

      <!-- RIGHT COLUMN -->
      <div class="col" style="position:relative;">
        {col_top_line}
        {col_bottom_line}
        <div style="
          position:absolute;
          top:0;left:3px;right:0;bottom:0;
          z-index:2;
          pointer-events:none;
          overflow:hidden;
          font-family:'Times New Roman',Times,serif;
          font-weight:bold;
          font-size:17px;
          color:rgba(0,0,0,0.10);
          line-height:1.55;
          white-space:nowrap;
          user-select:none;
          padding:4px 2px;
        ">{watermark_content}</div>

        <div class="section-upper">
          <div class="box-inner-wrap">
            <div class="upper-content">
              <div class="qr-box">
                <img src="{qr_file}" alt="QR Code">
              </div>
              <div class="u-title">Check Gate Copy</div>
              <div class="u-bold-center" style="line-height:1;font-size:13px;">TRANSPORT CHALLAN<br>FORM &quot;D&quot;</div>
              <div class="u-center">[Rules 9]</div>
              <div class="u-small-center">(See section 23-C of Mines &amp; Minerals (Development &amp; Regulation) Act. 1957)</div>
              <div class="u-normal">ORIGINAL (NOT TRANSFERABLE)</div>

              <div class="u-serial-row">
                <div>Serial Number : <strong>{pass_no}</strong></div>
                <div style="display:flex;flex-direction:row;align-items:flex-end;font-size:9.5px;">
                  <span style="white-space:nowrap;flex-shrink:0;">Date :&nbsp;</span>
                  <div style="min-width:60px;margin-left:10px;">
                    <div style="text-align:left;white-space:nowrap;">{dispatch_date}</div>
                    <div class="u-dash-line"></div>
                  </div>
                </div>
              </div>

              <div class="u-bold-center">Transportation for Inter State/Intra State</div>
              <div class="u-normal">(To be filled by the Dealer before transport of mineral)</div>

              <div class="u-field-row">
                <div class="u-label" style="width:50%;flex-shrink:0">1. Name and Address of the Dealer</div>
                <div class="u-field-val" style="flex:1">&nbsp;&nbsp;{consigner}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row">
                <div class="u-label" style="width:50%;flex-shrink:0">2. Details of the Dealer&apos;s Permit</div>
                <div class="u-field-val" style="flex:1">{location}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row">
                <div class="u-label" style="width:50%;flex-shrink:0">3. Name of the Mineral/Grade</div>
                <div class="u-field-val" style="flex:1"><strong>STONE Stone Metal </strong></div>
              </div>

              <div class="u-normal">4. Name and address of the purchaser to whim mineral has been sold and to be supplied</div>
              <div class="u-field-val" style="
                display:block;
                width:100%;
                box-sizing:border-box;
                white-space: normal;
                font-size:8.8px;
                word-break: break-word;
                overflow-wrap: anywhere;
                line-height:1.15;
              ">
              {purchaser}
              <div class="u-dash-line"></div>
              </div>

              <div class="u-field-row">
                <div style="width:28%;flex-shrink:0">5. Quantity (in<br>Cft)</div>
                <div class="u-field-val" style="width:16%;flex-shrink:0;text-align:center;">{qty:.3f}<div class="u-dash-line"></div></div>
                <div style="width:22%;flex-shrink:0;padding-left:4px">Vehicle No.</div>
                <div class="u-field-val" style="flex:1;text-align:center;">{vehicle}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row" style="align-items:flex-end;">
                <div style="width:44%;flex-shrink:0;line-height:1.3">6. Sale Price as mentioned in<br>INVOICE (Submitted to Sales<br>Tax Department) per MT/CFT/M3</div>
                <div style="width:10%;flex-shrink:0;font-size:9.5px;">
                  20.00<br><br>
                  <div class="u-dash-line"></div>
                </div>
                <div style="width:13%;flex-shrink:0;padding-left:3px;line-height:1.3;font-size:9.5px;text-align:center;">Total<br>Sale<br>Price</div>
                <div style="flex:1;font-size:9.5px;text-align:center;">
                  {total}<br><br>
                  <div class="u-dash-line"></div>
                </div>
              </div>

              <div class="u-field-row">
                <div style="width:32%;flex-shrink:0">7. Rate of Royalty</div>
                <div class="u-field-val" style="width:18%;flex-shrink:0">NA<br><br><div class="u-dash-line"></div></div>
                <div style="width:20%;flex-shrink:0;padding-left:3px">Royalty<br>Amount</div>
                <div class="u-field-val" style="flex:1">NA<br><br><div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row">
                <div style="width:44%;flex-shrink:0">8. Name and address of Vehicle<br>owners</div>
                <div class="u-field-val" style="flex:1;text-align:center;">NA<div class="u-dash-line"></div></div>
              </div>

              <div>
                <br>
                <div class="u-normal">9. Name and address of the Driver in case the minerals is to be transported by Road</div>
                <div style="font-size:9.5px;margin-top:-10px;"><br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;NA&nbsp;<div style="border-bottom:1px dashed #000;width:calc(100% + 20px);margin-left:-10px;"></div></div>
              </div>

              <div style="font-size:9.5px;">
                <div style="display:flex;flex-direction:row;align-items:flex-end;">
                  <div style="width:50%;flex-shrink:0;">
                    <div>10. Place of delivery of</div>
                    <div>Mineral</div>
                    <div style="display:inline-block; padding-left:22px; width:260px;">
                      <div style="width:auto; height: auto; margin-left: 73px;margin-top: -18px;">
                        <div style="
                          margin-bottom:4px;
                          width:100%;
                          white-space: normal;
                          word-wrap: break-word;
                          overflow-wrap: break-word;
                          line-height:1.2;
                        ">
                          {delivery}
                        </div>
                        <div style="border-bottom:1px dashed #000; width:100%;"></div>
                      </div>
                    </div>
                  </div>
                  <div style="flex:1;padding-left:4px;display:flex;flex-direction:column;align-items:flex-end;margin-top:0px;">
                    <div style="display:flex;flex-direction:row;align-items:flex-start;">
                      <div style="flex-shrink:0;padding-right:3px;">Route</div>
                      <div style="flex-shrink:0;">
                        Direct to Destination<br>by Road
                        <div style="border-bottom:1px dashed #000;width:100%;margin-top:4px;"></div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div class="u-field-row">
                <div style="width:32%;flex-shrink:0">Distance in (K.M.)</div>
                <div class="u-field-val" style="width:40%;margin-left:-23px">{distance}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-field-row" style="align-items:flex-end;">
                <div style="width:36%;flex-shrink:0">11. Date of dispatch of<br>Mineral</div>
                <div style="width:24%;flex-shrink:0">{dispatch_date}<div class="u-dash-line"></div></div>
                <div style="width:10%;flex-shrink:0">Time</div>
                <div style="flex:1">{dispatch_time}<div class="u-dash-line"></div></div>
              </div>

              <div class="u-normal">I/We here by declare that the above statements are correct and complete to the best of my/our Knowledge and belief.</div>

              <div class="u-field-row" style="justify-content:space-between">
                <div>Seal of Competent Officer</div>
                <div>Signature Of Dealer</div>
              </div>

              <div class="u-field-row" style="align-items:flex-end">
                <div style="flex-shrink:0;line-height:1.4">Challan Valid<br>Upto</div>
                <div class="u-field-val1" style="flex:1;margin-left:4px">{validity}<div class="u-dash-line"></div></div>
                <div style="flex-shrink:0;padding:0 4px">Printed on</div>
                <div class="u-field-val1" style="flex:1">{dispatch_date} {dispatch_time}<div class="u-dash-line"></div></div>
              </div>

            </div>
          </div>
        </div>

        {cut_row_html}

        <div class="h-divider"></div>

        <div class="section-lower">
          <div class="box-inner-wrap">
            <div class="lower-content">
              <table class="lower-table" style="margin-top:14px;">
                <tr class="title-row">
                  <th colspan="4">RESULT OF CHECKING IN ROUTE</th>
                </tr>
                <tr>
                  <td style="width:32%">Designation and Head Quaters of the authority by whom the transport of the mineral was checked.</td>
                  <td style="width:16%">Description of mineral</td>
                  <td style="width:22%">Quantity of the Mineral actually transported</td>
                  <td style="width:30%">Dated signature of the authority mentioned in column-1 and place of checking.</td>
                </tr>
                <tr class="empty-row">
                  <td></td><td></td><td></td><td></td>
                </tr>
              </table>
              <div class="lower-notes">
                <div class="note1" style="padding-left:12px;">Note- (1) Separate form should be used for each consignment</div>
                <div class="note2">(2) (a) In case of transport accross or byond check post a copy of the from should accompany the consignment.</div>
              </div>
            </div>
          </div>
        </div>

      </div>

      <div style="
          position:absolute;
          bottom:0;left:0;right:0;
          height:12px;
          z-index:10;
          overflow:hidden;
          white-space:nowrap;
          font-family:'Times New Roman',Times,serif;
          font-weight:normal;
          font-size:7px;
          color:#000;
          background:#fff;
          line-height:12px;
          padding-left:2px;
        ">{ticker_content}</div>
    </div>

    <div style="
        width:100%;
        text-align:center;
        font-size:11px;
        color:#333;
        padding:3px 6px;
        border-top:1px solid #ddd;
        height:20px;
        line-height:14px;
        overflow:hidden;
        text-overflow:ellipsis;
        white-space:nowrap;
        flex-shrink:0;
      ">
      https://mineralsportal.jharkhand.gov.in/portal/epass/ePassDealerFormD.aspx?iSY5RFSnLZ0WXdF1H2UhEImUGDAxwvxR01ykoRZr8qIk0mqv2WKVs
    </div>
  </div>
</div>"""

    return html


def generate_full_html(pages):
    wrapper = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ePass Dealer Form - Jharkhand Minerals Portal</title>
</head>
<body style="margin:0;padding:0;background:#ccc;">
"""
    for i, page in enumerate(pages):
        wrapper += page
        if i < len(pages) - 1:
            wrapper += '\n<div style="page-break-after:always;"></div>\n'
    wrapper += """
</body>
</html>"""
    return wrapper



# -------- STREAMLIT UI --------

st.set_page_config(page_title="Jharkhand ePass Receipt", page_icon="🧾", layout="centered")
st.title("🧾 Jharkhand Mineral Transit Challan")
st.caption("Enter challan number(s) → fetch details from mineralsportal.jharkhand.gov.in → download receipt.")

# Optional password lock (set APP_PASSWORD in Streamlit secrets)
try:
    pw_required = st.secrets.get("APP_PASSWORD", "")
except Exception:
    pw_required = ""
if pw_required:
    if st.text_input("App password", type="password") != pw_required:
        st.info("Enter the password to continue.")
        st.stop()

with st.form("challan_form"):
    raw = st.text_area(
        "Challan Number(s)",
        placeholder="e.g. EPASS/2026/12345, EPASS/2026/12346",
        height=80,
    )
    c1, c2 = st.columns(2)
    purchaser = c1.text_area("Purchaser full address", height=100)
    delivery = c2.text_area("Place of delivery", height=100)
    d1, d2 = st.columns(2)
    min_dist = d1.number_input("Min distance (KM)", 1, 500, 10)
    max_dist = d2.number_input("Max distance (KM)", 1, 500, 50)
    submitted = st.form_submit_button("Generate Receipt(s)", use_container_width=True)

if submitted:
    challans = [c.strip() for c in raw.replace("\n", ",").split(",") if c.strip()]
    if not challans:
        st.warning("Please enter at least one challan number.")
        st.stop()
    if not purchaser.strip() or not delivery.strip():
        st.warning("Please fill purchaser address and place of delivery.")
        st.stop()

    progress = st.progress(0, text="Fetching...")
    rows = []
    pages = []
    prev_consigner = None
    distance = str(random.randint(min_dist, max_dist))

    for i, ch in enumerate(challans):
        progress.progress((i) / len(challans), text=f"Fetching {ch} ...")
        try:
            data = scrape_data(ch)
            if prev_consigner is not None and data["consigner"] != prev_consigner:
                distance = str(random.randint(min_dist, max_dist))
            prev_consigner = data["consigner"]
            pages.append(generate_page(data, purchaser, delivery, distance))
            rows.append({
                "Challan": ch, "Status": "OK",
                "Vehicle": data["vehicle"],
                "Quantity": data["quantity"],
                "Distance (KM)": distance,
            })
        except Exception as e:
            rows.append({"Challan": ch, "Status": f"FAILED: {e}"})

    progress.progress(1.0, text="Done")
    st.dataframe(rows, use_container_width=True, hide_index=True)

    ok = [r for r in rows if r["Status"] == "OK"]
    failed = [r for r in rows if r["Status"] != "OK"]
    if failed:
        st.warning(f"{len(failed)} challan(s) failed - see table above.")
    if ok:
        full_html = generate_full_html(pages)
        st.download_button(
            "⬇️ Download Receipts (HTML - open & Print to PDF)",
            data=full_html,
            file_name="receipts.html",
            mime="text/html",
            use_container_width=True,
        )
        st.caption("Tip: open the downloaded file in Safari -> Share -> Print -> 'Save as PDF'. "
                   "Print settings: A4 Portrait, Margins: None, Background graphics: ON.")
        st.success(f"{len(ok)} receipt(s) ready.")
