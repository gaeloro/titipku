// TitipKu — logika frontend (fetch ke API backend yang sama).
const $ = (id) => document.getElementById(id);
let token = "";
let peran = "";

function pesan(teks) { $("pesan").textContent = teks; }

async function panggil(path, opsi = {}) {
  const r = await fetch(path, {
    ...opsi,
    headers: { "Content-Type": "application/json",
               ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  });
  const isi = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(isi.detail || `HTTP ${r.status}`);
  return isi;
}

async function daftar() {
  await panggil("/api/auth/daftar", {
    method: "POST",
    body: JSON.stringify({ email: $("email").value,
                           kata_sandi: $("sandi").value }),
  });
  pesan("Pendaftaran berhasil — silakan masuk.");
}

async function masuk() {
  const hasil = await panggil("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email: $("email").value,
                           kata_sandi: $("sandi").value }),
  });
  token = hasil.akses_token;
  peran = hasil.peran;
  $("kotak-auth").classList.add("tersembunyi");
  $("kotak-titip").classList.remove("tersembunyi");
  if (peran === "admin") $("kotak-admin").classList.remove("tersembunyi");
  pesan("Selamat datang!");
  await segarkan();
}

async function segarkan() {
  const { data } = await panggil("/api/titipan");
  const tbody = $("daftar-titipan");
  tbody.innerHTML = "";
  for (const t of data) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${t.kode}</td><td></td><td>${t.ukuran}</td>` +
      `<td>${t.status}</td><td>${t.biaya ?? "-"}</td>`;
    tr.children[1].textContent = t.nama_barang;
    const td = document.createElement("td");
    if (t.status === "dititipkan") {
      const b = document.createElement("button");
      b.textContent = "Ambil";
      b.dataset.ambil = t.id;
      b.addEventListener("click", () => ambil(t.id));
      td.appendChild(b);
    }
    tr.appendChild(td);
    tbody.appendChild(tr);
  }
  if (peran === "admin") {
    const r = await panggil("/api/admin/ringkasan");
    $("ringkasan").textContent = JSON.stringify(r, null, 2);
  }
}

async function titip() {
  const t = await panggil("/api/titipan", {
    method: "POST",
    body: JSON.stringify({ nama_barang: $("nama-barang").value,
                           ukuran: $("ukuran").value }),
  });
  pesan(`Titipan tercatat dengan kode ${t.kode}.`);
  await segarkan();
}

async function ambil(id) {
  const t = await panggil(`/api/titipan/${id}/ambil`, { method: "POST" });
  pesan(`Titipan ${t.kode} diambil. Biaya: Rp${t.biaya}.`);
  await segarkan();
}

$("tombol-daftar").addEventListener("click", () =>
  daftar().catch((e) => pesan(e.message)));
$("tombol-masuk").addEventListener("click", () =>
  masuk().catch((e) => pesan(e.message)));
$("tombol-titip").addEventListener("click", () =>
  titip().catch((e) => pesan(e.message)));
