"""
Adafruit Learning System. Adafruit publishes the full guide list as JSON at
/api/guides.json, so one request gives us every guide's title, summary,
author, link and image link. We never copy the guide text itself.
"""
import re

from ..items import make_item
from .base import BaseSource, StopSource, register

# Words worth turning into tags when they appear in a guide's title or summary.
TAG_WORDS = {
    "circuitpython": "CircuitPython", "arduino": "Arduino", "raspberry pi": "Raspberry Pi",
    "neopixel": "NeoPixel", "led": "LEDs", "3d print": "3D printing", "wearable": "Wearables",
    "sewing": "Sewing", "cosplay": "Cosplay", "costume": "Costume", "solder": "Soldering",
    "sensor": "Sensors", "robot": "Robotics", "iot": "IoT", "wifi": "WiFi", "bluetooth": "Bluetooth",
    "display": "Displays", "sound": "Audio", "audio": "Audio", "laser cut": "Laser cutting",
    "game": "Games", "keyboard": "Keyboards", "halloween": "Halloween", "holiday": "Holiday",
    "beginner": "Beginner", "getting started": "Beginner",
}


@register
class AdafruitGuides(BaseSource):
    parser_key = "adafruit_guides"

    def collect(self):
        url = f"{self.settings['api_url']}?count={int(self.settings.get('count', 5000))}"
        try:
            response = self.fetch(url)
        except StopSource:
            return []
        if response is False:
            return []
        if response is None:  # unchanged since last run
            return []
        try:
            payload = response.json()
        except ValueError as exc:
            self.error(url, f"not JSON: {exc}")
            return []
        return self.parse(payload)

    def parse(self, payload):
        items = []
        for wrapper in payload.get("guides", []):
            guide = wrapper.get("guide", wrapper) if isinstance(wrapper, dict) else None
            if not guide or not guide.get("guide_url") or not guide.get("title"):
                self.error(None, f"guide without title or link: {str(wrapper)[:120]}")
                continue
            tagline = (guide.get("tagline") or "").strip()
            summary = (guide.get("description") or "").strip()
            description = summary if not tagline else (f"{tagline} {summary}" if summary else tagline)
            text = f"{guide['title']} {tagline} {summary}".lower()
            tags = sorted({tag for word, tag in TAG_WORDS.items() if re.search(r"\b" + re.escape(word), text)})
            author = guide.get("author") or {}
            username = author.get("username")
            items.append(make_item(
                self.config,
                title=guide["title"],
                url=guide["guide_url"],
                description=description,
                creator={"name": author.get("name") or username,
                         "url": f"https://learn.adafruit.com/u/{username}" if username else None},
                hobby=self.settings.get("default_hobby"),
                project_type=self.settings.get("project_type"),
                tags=tags,
                image_url=guide.get("image_url"),
                published=None,
            ))
        return items
