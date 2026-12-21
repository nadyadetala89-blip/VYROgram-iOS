#!/usr/bin/env python3
"""Apply the native port patches only to their pinned upstream source tree."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from port_sources import missing_port_sources

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parent.parent
source = args.source.resolve()
pin = json.loads((root / "upstream.json").read_text())
actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
if actual != pin["commit"]:
    raise SystemExit("Upstream commit differs from upstream.json; refusing to apply a mismatched patch")
patches = [
    root / "patches" / "voidgram-port.patch",
    root / "patches" / "local-gifts-native.patch",
]
for patch in patches:
    if patch.name == "voidgram-port.patch":
        # The pinned upstream already declares tabBarBottomInset later in updateImpl.
        patch_text = patch.read_text()
        # The pinned upstream already declares inputPanelsInset. Remove both
        # demo-only duplicate declarations from the patch before applying it.
        patch_text = "".join(
            line for line in patch_text.splitlines(keepends=True)
            if not line.startswith("+        let inputPanelsInset: CGFloat")
            and not line.startswith("+        // Демо-ролик (узкое окно): нижние контролы ближе к низу.")
        )
        patch_text = patch_text.replace(
            "+        var tabBarBottomInset: CGFloat = panelsBottomInset\n"
            "+        if sidePlacement == nil {\n"
            "+            tabBarBottomInset += CGFloat(params.ayuLift)\n"
            "+        }\n",
            ""
        )
        patch_text = patch_text.replace(
            "@@ -220,6 +290,10 @@ final class TabBarControllerNode: ASDisplayNode {",
            "@@ -220,6 +290,6 @@ final class TabBarControllerNode: ASDisplayNode {"
        )
        # The pinned Telegram source requires isLoading in this initializer.
        patch_text = patch_text.replace(
            "+                        isSummarized: originalArguments.isSummarized,\n"
            "+                        parentMessage: originalArguments.parentMessage,",
            "+                        isSummarized: originalArguments.isSummarized,\n"
            "+                        isLoading: originalArguments.isLoading,\n"
            "+                        parentMessage: originalArguments.parentMessage,"
        )
        patch_text = patch_text.replace("@@ -199,10 +211,48 @@", "@@ -199,10 +211,49 @@")
        # The pinned source already declares inputPanelsInset in this layout scope.
        patch_text = patch_text.replace(
            "+        // Демо-ролик (узкое окно): нижние контролы ближе к низу.\\n"
            "+        let inputPanelsInset: CGFloat = conceptsDemoWindowHeightReduction > 0.0 ? 2.0 : 8.0\\n",
            ""
        )
        patch_text = patch_text.replace("@@ -2435,6 +2454,8 @@", "@@ -2435,6 +2454,6 @@")
        with tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False) as handle:
            handle.write(patch_text)
            patched_file = Path(handle.name)
        try:
            subprocess.run(["git", "apply", "--recount", "--check", str(patched_file)], cwd=source, check=True)
            subprocess.run(["git", "apply", "--recount", str(patched_file)], cwd=source, check=True)
        finally:
            patched_file.unlink(missing_ok=True)
    else:
        subprocess.run(["git", "apply", "--recount", "--check", str(patch)], cwd=source, check=True)
        subprocess.run(["git", "apply", "--recount", str(patch)], cwd=source, check=True)

# Apply small compatibility fixes for the pinned Telegram Swift sources after both patches.
def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if old not in text:
        raise SystemExit(f"Expected source pattern not found in {path}: {old[:120]!r}")
    path.write_text(text.replace(old, new, 1))

peer_info_icons = source / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/ListItems/PeerInfoScreenLabeledValueItem.swift"
# Add the accessibility branch by anchoring to a stable statement rather than the
# closing brace: upstream may add more icon cases or statements around this switch.
peer_info_text = peer_info_icons.read_text()
accessibility_anchor = "                self.iconButtonNode.accessibilityLabel = presentationData.strings.Profile_SendGift\n"
accessibility_start = peer_info_text.find("            switch icon {", peer_info_text.find("self.iconButtonNode.isHidden = false"))
accessibility_end = peer_info_text.find("self.iconButtonNode.accessibilityTraits = .button", accessibility_start)
if accessibility_start < 0 or accessibility_end < 0:
    raise SystemExit(f"Could not locate the icon accessibility switch in {peer_info_icons}")
accessibility_switch = peer_info_text[accessibility_start:accessibility_end]
if "case .calendar:" not in accessibility_switch:
    if accessibility_anchor not in accessibility_switch:
        raise SystemExit(f"Could not locate the gift accessibility label in {peer_info_icons}")
    peer_info_text = peer_info_text.replace(
        accessibility_anchor,
        accessibility_anchor + "            case .calendar:\n                self.iconButtonNode.accessibilityLabel = nil\n",
        1
    )
    peer_info_icons.write_text(peer_info_text)

# ContactsController in the pinned Telegram revision has no tab-switch callback.
# Keep the Contacts tab but remove the unsupported callback assignments added by the port.
root_controller = source / "submodules/TelegramUI/Sources/TelegramRootController.swift"
root_text = root_controller.read_text()
# Remove callback assignments that do not exist on ContactsController in this revision.
root_lines = root_text.splitlines(keepends=True)
clean_root_lines = []
skip_callback = False
for line in root_lines:
    if "contactsController.switchToChatsController =" in line:
        skip_callback = True
        continue
    if skip_callback:
        if line.strip() == "}":
            skip_callback = False
        continue
    clean_root_lines.append(line)
root_text = "".join(clean_root_lines)
root_controller.write_text(root_text)


local_gifts = source / "submodules/TelegramUI/Components/PeerInfo/PeerInfoScreen/Sources/AyuBadgeEditor.swift"
replace_once(
    local_gifts,
    "giftId: gift.id, title: gift.title, date:",
    'giftId: gift.id, title: gift.title ?? (ru ? "Подарок" : "Gift"), date:'
)

# The largest in-app logo is 100 pt (AyuSettingsHeaderItem); the icon picker is
# at most 72 pt. Ship 300 px previews for 3x screens instead of decoding 1254 px
# launcher artwork in these rows. Icon Composer keeps its full-size originals.
for name in ("Brand", "Blue", "Graphite"):
    preview = root / "assets/branding/previews" / (name + ".png")
    image_set = source / "submodules/TelegramUI/Images.xcassets/AyuGram" / (name + ".imageset")
    shutil.copy2(preview, image_set / "AyuGram.png")
    contents_path = image_set / "Contents.json"
    contents = json.loads(contents_path.read_text())
    contents["images"][0]["scale"] = "3x"
    contents_path.write_text(json.dumps(contents, indent=2) + "\n")

# VoidGram artwork replaces the launcher icons the patches ship: the full-bleed
# Icon Composer layers and the glass icons' backdrop and glass logo.
voidgram = root / "assets/branding/voidgram"
icons = source / "Telegram/Telegram-iOS"
for name, folder in (("Brand", "Telegram"), ("Blue", "AyuBlue"), ("Graphite", "AyuGraphite")):
    shutil.copy2(voidgram / (name + ".png"), icons / (folder + ".icon") / "Assets" / "AyuGram.png")
for name in ("GlassBlue", "GlassGraphite"):
    for layer in ("Background", "Logo"):
        shutil.copy2(voidgram / f"{name}-{layer}.png", icons / f"Ayu{name}.icon" / "Assets" / f"{layer}.png")
    shutil.copy2(voidgram / f"{name}-Preview.png", source / "submodules/TelegramUI/Images.xcassets/AyuGram" / f"{name}.imageset" / "AyuGram.png")

# The classic styles, redrawn with the VoidGram mark (assets/branding/voidgram/styles.py), and
# the MeiMei mascot in the Chibi slot. Each is one full-bleed layer on its own background colour;
# the picker shows a 300 px preview. Chibi2 is gone.
classic_fills = {
    "Default": "#2B2242", "Alt": "#9C7CFF", "Discord": "#5865F2", "Spotify": "#121212",
    "Extera": "#E53935", "Nothing": "#F4F4F4", "Bard": "#FFFFFF", "Yaplus": "#FBF4F8",
    "Win95": "#008080", "Chibi": "#2A282A", "Extera2": "#E53935",
}
classic_art = {"Chibi": "MeiMei"}
shutil.rmtree(icons / "AyuOriginalChibi2.icon")
shutil.rmtree(source / "submodules/TelegramUI/Images.xcassets/AyuGram/OriginalChibi2.imageset")
for name, fill in classic_fills.items():
    art = classic_art.get(name, name)
    bundle = icons / f"AyuOriginal{name}.icon"
    for old in (bundle / "Assets").iterdir():
        old.unlink()
    shutil.copy2(voidgram / "classic" / f"{art}.png", bundle / "Assets" / "VoidGram.png")
    icon = json.loads((bundle / "icon.json").read_text())
    red, green, blue = (int(fill[i:i + 2], 16) / 255 for i in (1, 3, 5))
    icon["fill"] = {"solid": f"extended-srgb:{red:.5f},{green:.5f},{blue:.5f},1.00000"}
    for group in icon["groups"]:
        for layer in group["layers"]:
            layer["image-name"] = "VoidGram.png"
            layer["name"] = f"VoidGram {art}"
            layer.pop("position", None)
    (bundle / "icon.json").write_text(json.dumps(icon, indent=2) + "\n")

    image_set = source / "submodules/TelegramUI/Images.xcassets/AyuGram" / f"Original{name}.imageset"
    for old in image_set.iterdir():
        old.unlink()
    shutil.copy2(voidgram / "classic" / f"{art}-Preview.png", image_set / "VoidGram.png")
    contents = {"images": [{"idiom": "universal", "filename": "VoidGram.png", "scale": "3x"}], "info": {"author": "xcode", "version": 1}}
    (image_set / "Contents.json").write_text(json.dumps(contents, indent=2) + "\n")

# iOS caches each alternate icon's flat rendering by its name, so MeiMei under the old
# AyuOriginalChibi name kept showing the chibi outside the clear appearance. A new name
# makes SpringBoard render it afresh.
(icons / "AyuOriginalChibi.icon").rename(icons / "AyuMeiMei.icon")

# Easter egg (Settings → VoidGram → More → Other): @natsuk1n_dev's music, played from the bundle.
shutil.copy2(root / "assets/easter/NatsukinMusic.mp3", source / "submodules/TelegramUI/Resources/NatsukinMusic.mp3")

for badge_name in ("ExteraBadge", "ExteraDeveloperBadge"):
    badge_src = root / "assets" / "branding" / f"{badge_name}.imageset"
    if badge_src.is_dir():
        badge_dst = source / "submodules" / "TelegramUI" / "Images.xcassets" / "AyuGram" / f"{badge_name}.imageset"
        badge_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(badge_src, badge_dst, dirs_exist_ok=True)

app_badge_src = root / "assets" / "branding" / "AppBadge@3x.png"
if app_badge_src.is_file():
    app_badge_dst = source / "submodules" / "TelegramUI" / "Images.xcassets" / "Components" / "AppBadge.imageset" / "AppBadge@3x.png"
    app_badge_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(app_badge_src, app_badge_dst)

# TelegramUIResources includes Resources/**/* in the application bundle.
font_src = root / "assets" / "fonts" / "YSMusic-HeadlineBold.ttf"
font_dst = source / "submodules" / "TelegramUI" / "Resources" / font_src.name
font_dst.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(font_src, font_dst)

# VoidGram settings pull-down easter egg image, bundled the same way.
eblan_src = root / "assets" / "easter" / "AyuEblan.png"
if eblan_src.is_file():
    shutil.copy2(eblan_src, source / "submodules" / "TelegramUI" / "Resources" / eblan_src.name)

# Bubble skins (AyuBubbleSkin.swift): the gold frame's 9-slice and ornaments and the grey
# skin's pattern tile, loaded from the bundle by name. Rebuilt by assets/bubbles/*.py.
for bubble_asset in sorted((root / "assets" / "bubbles").glob("VoidGramBubble*@3x.png")):
    shutil.copy2(bubble_asset, source / "submodules" / "TelegramUI" / "Resources" / bubble_asset.name)
# The first screen's logo and the wallpapers offered in Themes, colours & badges, by name too.
shutil.copy2(root / "assets" / "welcome" / "VoidGramWelcomeLogo@3x.png", source / "submodules" / "TelegramUI" / "Resources" / "VoidGramWelcomeLogo@3x.png")
for wallpaper in sorted((root / "assets" / "wallpapers").glob("VoidGramWallpaper*.jpg")):
    shutil.copy2(wallpaper, source / "submodules" / "TelegramUI" / "Resources" / wallpaper.name)

missing = missing_port_sources(source)
if missing:
    raise SystemExit("Port patch is missing required native source files:\n" + "\n".join(missing))
print("Applied native VoidGram changes to " + actual)
