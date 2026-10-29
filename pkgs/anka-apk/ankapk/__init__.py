"""Anka APK motoru.

APK dosyalarini Linux tarafinda, Android araci olmadan inceleyen saf Python
kutuphanesi.  AndroidManifest.xml (ikili XML) ve resources.arsc dosyalarini
kendimiz ayristirir; harici bagimlilik yoktur.
"""

from ankapk.analyze import ApkError, ApkInfo, analyze_apk, analyze_path  # noqa: F401

__version__ = "0.1.0"
