import json

from PIL import Image

from add_products import add_from_inbox, parse_listings

LISTING = """
<!-- <img class="pro4" src="old.png" /><p class="title2">Retired model</p> -->
<img class="pro4" src="Dell/New Model.png" />
<p class="title2"> Dell 14 Laptop
<p class="sp"><span class="price2">$739</span> $1,539</p>
<p class="txt">- CPU : Intel Core 5<br /> - RAM : 8GB DDR5 = 16GB = xxx <br> - Storage : 512GB<br>
- Display\u200b : 14" FHD<br></p>
<img class="pro4" src="Apple/Pods.png" /><p class="title2">Apple AirPods 4</p>
"""


def test_listing_gives_current_price_specs_and_skips_accessories():
    [item] = parse_listings(LISTING, "https://cccomputerkh.com/index.html", "Laptop")

    assert (item["Product_Name"], item["Brand"], item["Price"]) == ("Dell 14 Laptop", "Dell", 1539)
    assert (item["CPU"], item["RAM"], item["Storage"], item["Display"]) == (
        "Intel Core 5", "8GB DDR5", "512GB", '14" FHD'
    )
    assert item["Image_URL"] == "https://cccomputerkh.com/Dell/New%20Model.png"


def test_inbox_photo_becomes_a_product_and_bad_files_stay(tmp_path):
    inbox, images, products = tmp_path / "new", tmp_path / "images", tmp_path / "products.json"
    inbox.mkdir()
    images.mkdir()
    products.write_text(json.dumps([{"Product_ID": "LAP002", "Product_Name": "Old"}]), encoding="utf-8")
    Image.new("RGB", (600, 600), "red").save(inbox / "Lenovo ThinkPad T14.png")
    (inbox / "broken.jpg").write_bytes(b"not an image")

    added, skipped = add_from_inbox(inbox, images, products)

    assert [(r["Product_ID"], r["Product_Name"], r["Brand"]) for r in added] == [
        ("LAP003", "Lenovo ThinkPad T14", "Lenovo")
    ]
    assert (images / "LAP003.png").is_file()
    assert [p.name for p in inbox.iterdir()] == ["broken.jpg"]
    assert len(skipped) == 1
    assert len(json.loads(products.read_text(encoding="utf-8"))) == 2
