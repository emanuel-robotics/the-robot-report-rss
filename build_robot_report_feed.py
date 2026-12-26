import datetime
import email.utils
import html
import re
import urllib.request
import xml.etree.ElementTree as ET

BING_RSS_URL = (
    "https://www.bing.com/news/search?"
    "q=site%3atherobotreport.com+news&qft=sortbydate%3d%221%22&format=rss"
)
FALLBACK_IMG = "https://emanuel-robotics.github.io/the-robot-report-rss/assets/robot-report-cover.jpg"


def fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) FeedBuilder/1.0",
            "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def find_bing_image(item: ET.Element) -> str:
    # Procura tags comuns de imagem em RSS/Bing News (enclosure, media:content, News:Image)
    enc = item.find("enclosure")
    if enc is not None and enc.attrib.get("url"):
        return enc.attrib["url"].strip()

    for elem in item.iter():
        local = elem.tag.split("}")[-1].lower()
        if local in ("thumbnail", "image", "content"):
            url = (elem.attrib.get("url") or (elem.text or "")).strip()
            if url.startswith("http"):
                return url

    desc = item.findtext("description") or ""
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', desc, re.IGNORECASE)
    if m:
        return html.unescape(m.group(1)).strip()

    return ""


def main() -> None:
    raw = fetch_bytes(BING_RSS_URL)
    src_root = ET.fromstring(raw)
    src_channel = src_root.find("channel")
    if src_channel is None:
        raise RuntimeError("XML do Bing sem <channel>.")

    now_rfc = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc))

    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "The Robot Report (via Bing News)"
    ET.SubElement(channel, "link").text = "https://www.therobotreport.com/"
    ET.SubElement(channel, "description").text = "Feed enriquecido a partir do Bing News RSS"
    ET.SubElement(channel, "lastBuildDate").text = now_rfc

    for src_item in src_channel.findall("item"):
        title = (src_item.findtext("title") or "").strip()
        link = (src_item.findtext("link") or "").strip()
        pub_date = (src_item.findtext("pubDate") or now_rfc).strip()
        raw_desc = (src_item.findtext("description") or "").strip()

        clean_desc = re.sub(r"<[^>]+>", " ", html.unescape(raw_desc))
        clean_desc = re.sub(r"\s+", " ", clean_desc).strip()

        img = find_bing_image(src_item) or FALLBACK_IMG

        out_item = ET.SubElement(channel, "item")
        ET.SubElement(out_item, "title").text = title
        ET.SubElement(out_item, "link").text = link
        guid = ET.SubElement(out_item, "guid", isPermaLink="false")
        guid.text = link or title
        ET.SubElement(out_item, "pubDate").text = pub_date

        safe_img = html.escape(img, quote=True)
        safe_desc = html.escape(clean_desc)
        ET.SubElement(out_item, "description").text = (
            f'<p><img src="{safe_img}" alt=""></p><p>{safe_desc}</p>'
        )
        ET.SubElement(out_item, "enclosure", url=img, type="image/jpeg")

    tree = ET.ElementTree(rss)
    ET.indent(tree, space="  ")
    tree.write("feed.xml", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
