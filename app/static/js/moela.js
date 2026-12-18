/* Skrip ringan untuk halaman internal Moela. Tanpa library tambahan.
   Aturan membaca angka sama dengan app/angka.py: koma = desimal, titik tiga angka = ribuan. */
(function () {
  "use strict";

  var POLA_RIBUAN = /^[1-9]\d{0,2}(\.\d{3})+$/;
  var format = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });

  function baca(teks) {
    var t = String(teks || "").replace(/^\s*(rp\.?)?\s*/i, "").replace(/\s/g, "");
    if (!t) return null;
    if (t.indexOf(",") > -1) t = t.replace(/\./g, "").replace(",", ".");
    else if (POLA_RIBUAN.test(t)) t = t.replace(/\./g, "");
    return /^\d+(\.\d+)?$/.test(t) ? parseFloat(t) : null;
  }

  function kg(n) { return format.format(n) + " kg"; }

  // ---------- Modal yang harus terbuka lagi setelah gagal validasi ----------
  document.querySelectorAll("[data-tampil-awal]").forEach(function (el) {
    if (window.bootstrap) bootstrap.Modal.getOrCreateInstance(el).show();
  });

  // ---------- Terima ceri: tambah dan hapus baris, total berat ----------
  var tabel = document.querySelector("[data-setoran]");
  if (tabel) {
    var badan = tabel.querySelector("tbody");
    var contoh = document.getElementById("baris-baru");
    var total = document.getElementById("total-berat");
    var maks = parseInt(tabel.dataset.maks, 10) || 30;
    var urutan = badan.querySelectorAll("tr").length;

    var segarkan = function () {
      var baris = badan.querySelectorAll("tr");
      var jumlah = 0;
      baris.forEach(function (tr, i) {
        var berat = baca(tr.querySelector("[data-berat]").value);
        if (berat) jumlah += berat;
        tr.querySelectorAll("[data-label]").forEach(function (el) {
          el.setAttribute("aria-label", el.dataset.label + " baris " + (i + 1));
        });
        tr.querySelector("[data-hapus]").disabled = baris.length === 1;
      });
      total.textContent = kg(jumlah);
      document.getElementById("tambah-baris").disabled = baris.length >= maks;
    };

    document.getElementById("tambah-baris").addEventListener("click", function () {
      var html = contoh.innerHTML.replace(/__I__/g, urutan++);
      badan.insertAdjacentHTML("beforeend", html);
      segarkan();
      var terakhir = badan.querySelector("tr:last-child select");
      if (terakhir) terakhir.focus();
    });
    badan.addEventListener("click", function (e) {
      var tombol = e.target.closest("[data-hapus]");
      if (tombol && !tombol.disabled) { tombol.closest("tr").remove(); segarkan(); }
    });
    badan.addEventListener("input", segarkan);
    segarkan();
  }

  // ---------- Catat proses: sisa stok, rendemen, berat kemasan ----------
  var form = document.querySelector("[data-proses]");
  if (form) {
    var stok = JSON.parse(form.dataset.stok || "{}");
    var produk = JSON.parse(form.dataset.produk || "{}");
    var bawah = parseFloat(form.dataset.min), atas = parseFloat(form.dataset.max);
    var toleransi = parseFloat(form.dataset.toleransi || "0.1");
    var el = function (id) { return document.getElementById(id); };
    var kotak = el("hitung");

    var hitung = function () {
      var baris = [], tingkat = "";
      var persediaan = stok[el("source_lot_id").value];
      var masuk = baca(el("input_kg").value), keluar = baca(el("output_kg").value);
      var naik = function (t) { if (t === "salah" || tingkat !== "salah") tingkat = t; };

      if (persediaan !== undefined) baris.push("Stok lot sumber: " + kg(persediaan));
      if (masuk !== null && persediaan !== undefined) {
        if (masuk > persediaan) { baris.push("Input melebihi stok sebanyak " + kg(masuk - persediaan) + "."); naik("salah"); }
        else baris.push("Sisa stok setelah proses: " + kg(persediaan - masuk));
      }
      if (masuk && keluar !== null) {
        if (keluar > masuk) { baris.push("Output tidak boleh lebih besar dari input."); naik("salah"); }
        else {
          var persen = keluar / masuk * 100;
          var teks = "Rendemen: " + format.format(Math.round(persen * 10) / 10) + "%";
          if (persen < bawah || persen > atas) {
            teks += " (tidak biasa, lazimnya " + bawah + "–" + atas + "%). Pastikan angkanya benar.";
            naik("cek");
          }
          baris.push(teks);
        }
      }
      var pilihan = el("product_id"), jumlah = el("package_count");
      if (pilihan && jumlah && produk[pilihan.value] && parseInt(jumlah.value, 10) > 0) {
        var gram = produk[pilihan.value], n = parseInt(jumlah.value, 10), berat = n * gram / 1000;
        var teksKemasan = n + " kemasan × " + gram + " g = " + kg(berat);
        if (keluar && Math.abs(berat - keluar) > keluar * toleransi) {
          teksKemasan += ", tidak cocok dengan output " + kg(keluar) + ".";
          naik("salah");
        }
        baris.push(teksKemasan);
      }

      kotak.className = "hitung-langsung small mb-3" + (tingkat === "salah" ? " salah" : tingkat === "cek" ? " perlu-cek" : "");
      kotak.replaceChildren.apply(kotak, baris.map(function (t) {
        var d = document.createElement("div"); d.textContent = t; return d;
      }));
      kotak.hidden = baris.length === 0;
    };

    form.addEventListener("input", hitung);
    form.addEventListener("change", hitung);
    hitung();
  }
})();
