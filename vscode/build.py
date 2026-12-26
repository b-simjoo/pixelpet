#!/usr/bin/env python3
"""Packs the extension into pixelpet.vsix (a zip with two small manifests). Needs no Node tools."""
import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

here = Path(__file__).resolve().parent
p = json.loads((here / "package.json").read_text())
home = p["repository"]["url"]
facts = {"Code.Engine": p["engines"]["vscode"], "Code.ExtensionDependencies": "", "Code.ExtensionPack": "", "Code.ExtensionKind": ",".join(p["extensionKind"]),
         "Code.LocalizedLanguages": "", "Code.ExecutesCode": "true", "Services.Links.Source": home, "Services.Links.Getstarted": home, "Services.Links.GitHub": home,
         "Services.Links.Support": p["bugs"]["url"], "Services.Links.Learn": p["homepage"], "Services.Branding.Color": p["galleryBanner"]["color"],
         "Services.Branding.Theme": p["galleryBanner"]["theme"], "Services.GitHubFlavoredMarkdown": "true", "Services.Content.Pricing": p["pricing"],
         "Services.EnableMarketplaceQnA": "false"}
assets = {"Code.Manifest": "package.json", "Services.Content.Details": "README.md", "Services.Content.Changelog": "CHANGELOG.md",
          "Services.Content.License": "LICENSE.txt", "Services.Icons.Default": p["icon"]}
manifest = f'''<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Language="en-US" Id="{p["name"]}" Version="{p["version"]}" Publisher="{p["publisher"]}"/>
    <DisplayName>{escape(p["displayName"])}</DisplayName>
    <Description xml:space="preserve">{escape(p["description"])}</Description>
    <Tags>{escape(",".join(p["keywords"]))}</Tags>
    <Categories>{escape(",".join(p["categories"]))}</Categories>
    <GalleryFlags>Public</GalleryFlags>
    <License>extension/LICENSE.txt</License>
    <Icon>extension/{p["icon"]}</Icon>
    <Properties>
{chr(10).join(f'      <Property Id="Microsoft.VisualStudio.{k}" Value="{escape(v)}"/>' for k, v in facts.items())}
    </Properties>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Dependencies/>
  <Assets>
{chr(10).join(f'    <Asset Type="Microsoft.VisualStudio.{k}" Path="extension/{v}" Addressable="true"/>' for k, v in assets.items())}
  </Assets>
</PackageManifest>'''
types = '''<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension=".json" ContentType="application/json"/><Default Extension=".js" ContentType="application/javascript"/><Default Extension=".md" ContentType="text/markdown"/><Default Extension=".txt" ContentType="text/plain"/><Default Extension=".png" ContentType="image/png"/><Default Extension=".vsixmanifest" ContentType="text/xml"/></Types>'''
out = here / "pixelpet.vsix"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("extension.vsixmanifest", manifest)
    z.writestr("[Content_Types].xml", types)
    for name in ("package.json", "extension.js", "README.md", "CHANGELOG.md", p["icon"]):
        z.write(here / name, f"extension/{name}")
    z.write(here.parent / "LICENSE", "extension/LICENSE.txt")
print(out)
