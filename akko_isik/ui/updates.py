"""Ana pencerenin güncelleme bölümü: denetleme, indirme, kurma."""
import threading
import webbrowser

from .. import PREVIEW, __version__
from ..core import updater


class UpdateMixin:
    """MainWindow'a karışır: update_state, update_text, btn_check, btn_update ve quit_requested'ı kullanır."""

    def check_updates(self, silent=False):
        if PREVIEW or self.update_state["state"] in ("checking", "downloading"):
            return
        self.update_state.update(state="checking", silent=silent, error="", phase="check")

        def work():
            try:
                info = updater.check()
                self.update_state.update(state="available" if info else "none", info=info)
            except Exception as e:  # ağ yok, GitHub cevap vermedi vb.
                self.update_state.update(state="error", error=str(e))

        threading.Thread(target=work, daemon=True).start()

    def start_update(self):
        info = self.update_state.get("info")
        if not info:
            return
        if not updater.can_self_update() or not info.get("asset_url"):
            webbrowser.open(info.get("url") or "https://github.com/" + updater.REPO + "/releases")
            return
        self.update_state.update(state="downloading", progress=0.0, phase="download", silent=False)

        def work():
            try:
                path = updater.download(info["asset_url"], sha256_url=info.get("sha256_url"),
                                        progress=lambda f: self.update_state.update(progress=f))
                self.update_state.update(state="ready", path=path)
            except Exception as e:
                self.update_state.update(state="error", error=str(e))

        threading.Thread(target=work, daemon=True).start()

    def _render_update(self):
        if PREVIEW:
            self.update_text.setText("Bu bir önizleme sürümü, kendini güncellemez. Asıl uygulaman ayrı çalışır; "
                                     "önizlemeyi kapatınca klavyeyi geri alır.")
            return
        u = self.update_state
        st = u["state"]
        info = u.get("info") or {}
        self.btn_check.setEnabled(st not in ("checking", "downloading"))
        self.btn_update.setVisible(st in ("available", "downloading"))
        self.btn_update.setEnabled(st == "available")
        text = {
            "idle": "Kullandığın sürüm: v%s" % __version__,
            "checking": "Yeni sürüm denetleniyor...",
            "none": "Güncelsin. Kullandığın sürüm: v%s" % __version__,
            "available": "Yeni sürüm hazır: v%s (kullandığın v%s)" % (info.get("version", "?"), __version__),
            "downloading": "İndiriliyor: %%%d" % int(u.get("progress", 0) * 100),
            "ready": "Kuruluyor, uygulama yeniden başlayacak...",
            "error": "Denetlenemedi. İnternet bağlantını kontrol et. (%s)" % u.get("error", ""),
        }[st]
        if st == "error" and u.get("phase") == "download":
            text = ("Güncelleme indirilemedi; kullandığın sürüm bozulmadı. Tekrar denemek için "
                    "Güncellemeleri denetle'ye bas. (%s)" % u.get("error", ""))
        if st == "error" and u.get("silent"):
            text = "Kullandığın sürüm: v%s" % __version__
        if st == "available" and not updater.can_self_update():
            self.btn_update.setText("Sürüm sayfasını aç")
        self.update_text.setText(text)
        if st == "ready" and not u.get("installing"):
            u["installing"] = True
            updater.install_and_restart(u["path"])
            self.quit_requested.emit()
