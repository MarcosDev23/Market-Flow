(function () {
  const fmtMoney = (v, currency) => {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    try {
      return new Intl.NumberFormat("pt-BR", {
        style: "currency",
        currency: currency || "BRL",
        maximumFractionDigits: 2,
      }).format(v);
    } catch {
      return Number(v).toFixed(2);
    }
  };

  const fmtNum = (v, digits = 2) => {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    return new Intl.NumberFormat("pt-BR", {
      maximumFractionDigits: digits,
    }).format(v);
  };

  const fmtDelta = (change, pct, currency) => {
    if (change === null || change === undefined) return "—";
    const sign = change >= 0 ? "+" : "";
    const pctStr =
      pct === null || pct === undefined ? "" : ` (${sign}${pct.toFixed(2)}%)`;
    return `${sign}${fmtMoney(change, currency)}${pctStr}`;
  };

  // ---------- DATAS (EIXO/TOOLTIP) ----------
  const TZ = "America/Sao_Paulo";

  const DF_TIME = new Intl.DateTimeFormat("pt-BR", {
    timeZone: TZ,
    hour: "2-digit",
    minute: "2-digit",
  });

  const DF_DAY = new Intl.DateTimeFormat("pt-BR", {
    timeZone: TZ,
    day: "2-digit",
    month: "2-digit",
  });

  const DF_FULL = new Intl.DateTimeFormat("pt-BR", {
    timeZone: TZ,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  const DF_MONTH_YEAR = new Intl.DateTimeFormat("pt-BR", {
    timeZone: TZ,
    month: "short",
    year: "2-digit",
  });

  function parseTs(ts) {
    const d = new Date(ts);
    return Number.isNaN(d.getTime()) ? null : d;
  }

  function fmtXAxis(ts, range) {
    const d = parseTs(ts);
    if (!d) return "";

    const r = (range || "1d").toLowerCase();
    if (r === "1d") return DF_TIME.format(d); // 10:15
    if (r === "5d") return DF_DAY.format(d); // 24/02
    if (r === "1m" || r === "6m" || r === "ytd" || r === "1y")
      return DF_DAY.format(d);
    if (r === "5y") return DF_MONTH_YEAR.format(d); // fev/26
    return DF_DAY.format(d);
  }

  function fmtTooltipTitle(ts) {
    const d = parseTs(ts);
    return d ? DF_FULL.format(d) : "";
  }

  // ---------- API ----------
  async function apiGet(url) {
    const r = await fetch(url, { headers: { Accept: "application/json" } });
    const data = await r
      .json()
      .catch(() => ({ ok: false, error: "JSON inválido" }));
    if (!r.ok || !data.ok) throw new Error(data.error || `HTTP ${r.status}`);
    return data;
  }

  async function loadFx() {
    const el = document.querySelector("#usdbrl");
    if (!el) return;
    try {
      const data = await apiGet("/api/usdbrl");
      el.textContent = fmtNum(data.rate, 4);
    } catch {
      el.textContent = "—";
    }
  }

  function setDeltaColor(el, change) {
    if (!el) return;
    if (change === null || change === undefined) {
      el.style.color = "";
      return;
    }
    el.style.color = change >= 0 ? "var(--ok)" : "var(--danger)";
  }

  async function loadCardsFromContainer(container) {
    if (!container) return;
    const market = container.dataset.market || "b3";
    const cards = container.querySelectorAll("[data-symbol]");

    for (const card of cards) {
      const symbol = card.dataset.symbol;
      try {
        const q = await apiGet(
          `/api/quote/${encodeURIComponent(symbol)}?m=${encodeURIComponent(market)}`,
        );
        const nameEl = card.querySelector(".name");
        const priceEl = card.querySelector(".price");
        const deltaEl = card.querySelector(".delta");

        if (nameEl) nameEl.textContent = q.name || symbol;
        if (priceEl) priceEl.textContent = fmtMoney(q.price, q.currency);
        if (deltaEl)
          deltaEl.textContent = fmtDelta(q.change, q.changePct, q.currency);
        setDeltaColor(deltaEl, q.change);
      } catch {
        const nameEl = card.querySelector(".name");
        if (nameEl) nameEl.textContent = "Indisponível";
      }
    }
  }

  async function renderQuoteCard({ symbol, market, showActions }) {
    const wrap = document.createElement("div");
    wrap.className = "card";

    wrap.innerHTML = `
      <div class="row between">
        <div>
          <div class="ticker">${symbol}</div>
          <div class="name muted">Carregando…</div>
        </div>
        <div class="right">
          <div class="price">—</div>
          <div class="delta muted">—</div>
        </div>
      </div>
      <div class="row between mt">
        <a class="btn light" href="/empresa/${encodeURIComponent(
          symbol,
        )}?m=${encodeURIComponent(market)}">Ver gráfico</a>
        ${
          showActions
            ? `
        <form method="post" action="/carteira/adicionar" class="row gap">
          <input type="hidden" name="symbol" value="${symbol}" />
          <input type="hidden" name="market" value="${market}" />
          <button class="btn" type="submit">Adicionar</button>
        </form>`
            : ""
        }
      </div>
    `;

    try {
      const q = await apiGet(
        `/api/quote/${encodeURIComponent(symbol)}?m=${encodeURIComponent(market)}`,
      );
      wrap.querySelector(".name").textContent = q.name || symbol;
      wrap.querySelector(".price").textContent = fmtMoney(q.price, q.currency);

      const deltaEl = wrap.querySelector(".delta");
      deltaEl.textContent = fmtDelta(q.change, q.changePct, q.currency);
      setDeltaColor(deltaEl, q.change);
    } catch {
      wrap.querySelector(".name").textContent = "Não encontrado / indisponível";
    }
    return wrap;
  }

  function drawSparkline(canvas, labels, data, change) {
    const ctx = canvas.getContext("2d");
    const color =
      change !== null && change !== undefined && change < 0
        ? "rgba(255,91,91,.9)"
        : "rgba(71,209,140,.9)";

    if (canvas._chart) {
      canvas._chart.destroy();
      canvas._chart = null;
    }

    canvas._chart = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            data,
            borderColor: color,
            borderWidth: 2,
            pointRadius: 0,
            tension: 0.25,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { enabled: false } },
        scales: { x: { display: false }, y: { display: false } },
      },
    });
  }

  async function hydratePortfolioCard(card) {
    const symbol = card.dataset.symbol;
    const market = card.dataset.market || "b3";

    try {
      const q = await apiGet(
        `/api/quote/${encodeURIComponent(symbol)}?m=${encodeURIComponent(market)}`,
      );
      card.querySelector(".price").textContent = fmtMoney(q.price, q.currency);
      const deltaEl = card.querySelector(".delta");
      deltaEl.textContent = fmtDelta(q.change, q.changePct, q.currency);
      setDeltaColor(deltaEl, q.change);

      const hist = await apiGet(
        `/api/history/${encodeURIComponent(
          symbol,
        )}?m=${encodeURIComponent(market)}&range=1d`,
      );
      const canvas = card.querySelector("canvas");
      if (canvas) {
        const closes = hist.points.map((p) => p.close);
        const labels = hist.points.map((p) => p.t);
        drawSparkline(canvas, labels, closes, q.change);
      }
    } catch {
      // ignore
    }
  }

  // ✅ CORRIGIDO: sem chave extra e com range/currency
  function drawMainChart(canvas, labels, data, isDown, range, currency) {
    const ctx = canvas.getContext("2d");
    const color = isDown ? "rgba(255,91,91,.9)" : "rgba(71,209,140,.9)";

    if (canvas._chart) {
      canvas._chart.destroy();
      canvas._chart = null;
    }

    canvas._chart = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            data,
            borderColor: color,
            borderWidth: 2,
            pointRadius: 0,
            tension: 0.2,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            enabled: true,
            callbacks: {
              title: (items) => {
                const ts = items?.[0]?.label; // label já é o timestamp (ISO)
                return fmtTooltipTitle(ts);
              },
              label: (ctx) => {
                const v = ctx.parsed.y;
                return ` ${fmtMoney(v, currency)}`;
              },
            },
          },
        },
        scales: {
          x: {
            grid: { color: "rgba(255,255,255,.05)" },
            ticks: {
              maxTicksLimit: (range || "").toLowerCase() === "1d" ? 6 : 5,
              color: "rgba(255,255,255,.35)",
              // ✅ Chart.js category scale: value é o índice; pega label via getLabelForValue
              callback: function (value) {
                const ts = this.getLabelForValue(value);
                return fmtXAxis(ts, range);
              },
            },
          },
          y: {
            grid: { color: "rgba(255,255,255,.05)" },
            ticks: { maxTicksLimit: 5, color: "rgba(255,255,255,.35)" },
          },
        },
      },
    });
  }

  async function initCompanyPage(root) {
    const symbol = root.dataset.symbol;
    const market = root.dataset.market || "b3";

    const nameEl = document.querySelector("#company-name");
    const priceEl = document.querySelector("#company-price");
    const deltaEl = document.querySelector("#company-delta");

    const openEl = document.querySelector("#st-open");
    const volEl = document.querySelector("#st-vol");
    const lowEl = document.querySelector("#st-low");
    const highEl = document.querySelector("#st-high");
    const prevEl = document.querySelector("#st-prev");
    const curEl = document.querySelector("#st-cur");

    const chartCanvas = document.querySelector("#mainChart");
    let latestQuote = null;

    async function refreshQuote() {
      latestQuote = await apiGet(
        `/api/quote/${encodeURIComponent(symbol)}?m=${encodeURIComponent(market)}`,
      );
      nameEl.textContent = `${latestQuote.name} (${latestQuote.symbol})`;
      priceEl.textContent = fmtMoney(latestQuote.price, latestQuote.currency);
      deltaEl.textContent = `${fmtDelta(
        latestQuote.change,
        latestQuote.changePct,
        latestQuote.currency,
      )} Hoje`;
      setDeltaColor(deltaEl, latestQuote.change);

      openEl.textContent = fmtMoney(latestQuote.open, latestQuote.currency);
      volEl.textContent = fmtNum(latestQuote.volume, 0);
      lowEl.textContent = fmtMoney(latestQuote.low, latestQuote.currency);
      highEl.textContent = fmtMoney(latestQuote.high, latestQuote.currency);
      prevEl.textContent = fmtMoney(
        latestQuote.previousClose,
        latestQuote.currency,
      );
      curEl.textContent = latestQuote.currency || "—";
    }

    async function refreshHistory(range) {
      const hist = await apiGet(
        `/api/history/${encodeURIComponent(
          symbol,
        )}?m=${encodeURIComponent(market)}&range=${encodeURIComponent(range)}`,
      );
      const labels = hist.points.map((p) => p.t);
      const closes = hist.points.map((p) => p.close);
      const isDown =
        latestQuote && latestQuote.change !== null && latestQuote.change < 0;

      // ✅ CORRIGIDO: passa range e currency
      drawMainChart(
        chartCanvas,
        labels,
        closes,
        isDown,
        range,
        latestQuote?.currency || "BRL",
      );
    }

    const chips = root.querySelectorAll(".chip");
    chips.forEach((ch) => {
      ch.addEventListener("click", async () => {
        chips.forEach((x) => x.classList.remove("active"));
        ch.classList.add("active");
        try {
          await refreshHistory(ch.dataset.range);
        } catch {}
      });
    });

    try {
      await refreshQuote();
      await refreshHistory("1d");
    } catch {
      nameEl.textContent = "Dados indisponíveis";
    }
  }

  // ---------- TOP 5 (opcional) ----------
  async function loadTop5(by = "volume") {
    const container = document.querySelector("#top-list");
    if (!container) return;

    container.innerHTML = "";
    for (let i = 0; i < 5; i++) {
      const sk = document.createElement("div");
      sk.className = "card";
      sk.innerHTML = `
        <div class="row between">
          <div>
            <div class="ticker">—</div>
            <div class="name muted">Carregando…</div>
          </div>
          <div class="right">
            <div class="price">—</div>
            <div class="delta muted">—</div>
          </div>
        </div>
      `;
      container.appendChild(sk);
    }

    try {
      const data = await apiGet(`/api/top5?by=${encodeURIComponent(by)}`);
      container.innerHTML = "";

      for (const it of data.items) {
        const symbol = it.symbol;
        const market = it.market || "b3";

        const a = document.createElement("a");
        a.className = "card";
        a.href = `/empresa/${encodeURIComponent(
          symbol,
        )}?m=${encodeURIComponent(market)}`;

        a.innerHTML = `
          <div class="row between">
            <div>
              <div class="ticker">${symbol}</div>
              <div class="name muted">${it.name || symbol}</div>
            </div>
            <div class="right">
              <div class="price">${fmtMoney(it.price, it.currency)}</div>
              <div class="delta muted">${fmtDelta(
                it.change,
                it.changePct,
                it.currency,
              )}</div>
            </div>
          </div>
        `;

        const deltaEl = a.querySelector(".delta");
        setDeltaColor(deltaEl, it.change);

        container.appendChild(a);
      }
    } catch (e) {
      container.innerHTML = `<div class="muted">Não foi possível carregar o Top 5. (${e.message})</div>`;
    }
  }

  function initTop5Home() {
    const select = document.querySelector("#topFilter");
    const current = select ? select.value : "volume";
    loadTop5(current);
    if (select) {
      select.addEventListener("change", () => loadTop5(select.value));
    }
  }

  // ---------- MOVERS (Em alta / Em baixa + busca local) ----------
  let HOME_CACHE = { dir: "up", items: [] };

  function renderHomeCards(items) {
    const container = document.querySelector("#movers-list");
    if (!container) return;

    container.innerHTML = "";

    for (const it of items) {
      const symbol = it.symbol;
      const market = it.market || "b3";

      const a = document.createElement("a");
      a.className = "card";
      a.href = `/empresa/${encodeURIComponent(
        symbol,
      )}?m=${encodeURIComponent(market)}`;

      a.dataset.search = `${symbol} ${it.name || ""}`.toLowerCase();

      a.innerHTML = `
        <div class="row between">
          <div>
            <div class="ticker">${symbol}</div>
            <div class="name muted">${it.name || symbol}</div>
          </div>
          <div class="right">
            <div class="price">${fmtMoney(it.price, it.currency)}</div>
            <div class="delta muted">${fmtDelta(
              it.change,
              it.changePct,
              it.currency,
            )}</div>
          </div>
        </div>
      `;

      const deltaEl = a.querySelector(".delta");
      setDeltaColor(deltaEl, it.change);

      container.appendChild(a);
    }
  }

  function applyHomeSearchFilter(query) {
    const q = (query || "").trim().toLowerCase();
    const cards = document.querySelectorAll("#movers-list .card");
    let visible = 0;

    cards.forEach((c) => {
      const ok = !q || (c.dataset.search || "").includes(q);
      c.style.display = ok ? "" : "none";
      if (ok) visible++;
    });

    const meta = document.querySelector("#homeMeta");
    if (meta)
      meta.textContent = `${visible} exibidos • ${HOME_CACHE.items.length} carregados`;
  }

  async function loadHomeMovers(dir = "up") {
    const container = document.querySelector("#movers-list");
    const meta = document.querySelector("#homeMeta");
    if (!container) return;

    container.innerHTML = `<div class="muted">Carregando…</div>`;
    if (meta) meta.textContent = "Atualizando…";

    try {
      const data = await apiGet(
        `/api/movers?dir=${encodeURIComponent(dir)}&limit=10`,
      );
      HOME_CACHE.dir = dir;
      HOME_CACHE.items = data.items || [];

      renderHomeCards(HOME_CACHE.items);

      const search = document.querySelector("#homeSearch");
      applyHomeSearchFilter(search ? search.value : "");
    } catch (e) {
      container.innerHTML = `<div class="muted">Falha ao carregar movers. (${e.message})</div>`;
      if (meta) meta.textContent = "—";
    }
  }

  function initHomeMovers() {
    const segBtns = document.querySelectorAll(".seg-btn");
    const search = document.querySelector("#homeSearch");

    segBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        segBtns.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        loadHomeMovers(btn.dataset.dir);
      });
    });

    if (search) {
      search.addEventListener("input", () =>
        applyHomeSearchFilter(search.value),
      );
    }

    loadHomeMovers("up");
  }

  // exports
  window.B3Lite = {
    loadCardsFromContainer,
    renderQuoteCard,
    hydratePortfolioCard,
    initCompanyPage,
    initTop5Home,
    initHomeMovers,
  };

  document.addEventListener("DOMContentLoaded", loadFx);
})();
