/* Pulso demo dashboard: reads window.PULSO_DATA (written by `pulso demo` / `pulso export`). */
(() => {
  "use strict";

  const DATA = window.PULSO_DATA;
  const params = new URLSearchParams(window.location.search);

  const COLORS = {
    csat: "var(--ouro)",
    person_score: "#8c9bff",
    productivity: "var(--luz)",
    renewal_rate: "#2dd4bf",
    sales: "#f28c5c",
    nrr: "#b48cff",
    nps: "#ff7aa2",
    logo_churn: "#9aa4b2",
  };
  const PERCENT = new Set(["csat", "productivity", "renewal_rate", "nrr", "logo_churn", "response_rate"]);

  const TEXT = {
    pt: {
      locale: "pt-BR",
      skip: "Pular para o ranking",
      fictional: "Cidadela · empresa fictícia · dados de exemplo",
      eyebrow: "CSAT · NPS · ranking do time",
      title: "Satisfação do cliente que vira ranking do time",
      lead:
        "Cada resposta de pesquisa fica ligada ao gestor e ao social media que atenderam o cliente. " +
        "Junto com produtividade, renovações, vendas e receita retida, ela vira pontos no mês e no acumulado do ano.",
      filters: "Filtros",
      month: "Mês",
      period: "Período",
      team: "Time",
      scopeMonth: "No mês",
      scopeYtd: "No ano",
      managers: "Gestores",
      social: "Social media",
      ranking: "Ranking",
      trend: "NPS e CSAT no ano",
      rules: "Como os pontos são calculados",
      rulesNote: "As regras ficam num arquivo TOML: mudar a pontuação não exige mudar código.",
      perMonth: "por mês",
      noteMonth: (label) => `Pontos de ${label}.`,
      noteYtd: (label) => `Pontos somados de janeiro a ${label}. Os valores são do ano até o mês.`,
      kpi: { nps: "NPS", csat: "CSAT", response_rate: "Taxa de resposta", nrr: "NRR · receita retida" },
      answers: (n) => `${n} respostas`,
      surveys: (n) => `${n} pesquisas enviadas`,
      accounts: (n) => `${n} contas no início`,
      versus: "vs. mês anterior",
      yearSoFar: "no ano até o mês",
      points: "pts",
      noData: "sem dados",
      metrics: {
        csat: "CSAT",
        person_score_account_manager: "Nota do gestor",
        person_score_social_media: "Nota do social media",
        productivity: "Produtividade",
        renewal_rate: "Renovação",
        sales: "Vendas",
        nrr: "NRR",
        nps: "NPS",
        logo_churn: "Churn de contas",
      },
      announce: (label, scope, team) => `Ranking atualizado: ${label}, ${scope}, ${team}.`,
      chart: (label) => `Linhas do NPS e do CSAT de janeiro a ${label}.`,
      empty: "Sem dados ainda. Rode <code>uv run pulso demo</code> para gerar o exemplo.",
      footer:
        'Dados fictícios gerados por <code>pulso demo</code>. Código aberto em ' +
        '<a href="https://github.com/talissonadev/pulso">github.com/talissonadev/pulso</a> · ' +
        'feito por <a href="https://outzo.com.br">Talisson Augusto</a>.',
      switchTo: "EN",
      switchLabel: "Ver em inglês",
      brandLabel: "Pulso no GitHub",
      kpisLabel: "Indicadores da empresa",
    },
    en: {
      locale: "en",
      skip: "Skip to the ranking",
      fictional: "Cidadela · fictional company · sample data",
      eyebrow: "CSAT · NPS · team ranking",
      title: "Customer satisfaction that turns into team ranking",
      lead:
        "Every survey answer is tied to the account manager and the social media specialist who served the client. " +
        "Together with productivity, renewals, sales and revenue retention, it becomes points for the month and the year so far.",
      filters: "Filters",
      month: "Month",
      period: "Period",
      team: "Team",
      scopeMonth: "This month",
      scopeYtd: "Year to date",
      managers: "Account managers",
      social: "Social media",
      ranking: "Ranking",
      trend: "NPS and CSAT this year",
      rules: "How points are earned",
      rulesNote: "Rules live in a TOML file: changing the points needs no code change.",
      perMonth: "per month",
      noteMonth: (label) => `Points for ${label}.`,
      noteYtd: (label) => `Points added up from January to ${label}. Values are year to date.`,
      kpi: { nps: "NPS", csat: "CSAT", response_rate: "Response rate", nrr: "NRR · revenue retention" },
      answers: (n) => `${n} answers`,
      surveys: (n) => `${n} surveys sent`,
      accounts: (n) => `${n} accounts at start`,
      versus: "vs. previous month",
      yearSoFar: "year to date",
      points: "pts",
      noData: "no data",
      metrics: {
        csat: "CSAT",
        person_score_account_manager: "Manager rating",
        person_score_social_media: "Social media rating",
        productivity: "Productivity",
        renewal_rate: "Renewals",
        sales: "Sales",
        nrr: "NRR",
        nps: "NPS",
        logo_churn: "Logo churn",
      },
      announce: (label, scope, team) => `Ranking updated: ${label}, ${scope}, ${team}.`,
      chart: (label) => `NPS and CSAT lines from January to ${label}.`,
      empty: "No data yet. Run <code>uv run pulso demo</code> to generate the sample.",
      footer:
        'Fictional data generated by <code>pulso demo</code>. Open source at ' +
        '<a href="https://github.com/talissonadev/pulso">github.com/talissonadev/pulso</a> · ' +
        'made by <a href="https://outzo.com.br">Talisson Augusto</a>.',
      switchTo: "PT",
      switchLabel: "Ver em português",
      brandLabel: "Pulso on GitHub",
      kpisLabel: "Company indicators",
    },
  };

  const state = {
    lang: params.get("lang") === "en" ? "en" : "pt",
    cycle: null,
    scope: params.get("scope") === "ytd" ? "ytd" : "month",
    role: params.get("role") === "social_media" ? "social_media" : "account_manager",
  };

  const $ = (selector) => document.querySelector(selector);
  const t = () => TEXT[state.lang];

  function el(tag, attributes = {}, children = []) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attributes)) {
      if (key === "text") node.textContent = value;
      else if (key === "style") node.style.cssText = value;
      else node.setAttribute(key, value);
    }
    for (const child of [].concat(children)) {
      if (child != null) node.append(child);
    }
    return node;
  }

  function number(value, digits = 1) {
    return new Intl.NumberFormat(t().locale, { maximumFractionDigits: digits }).format(value);
  }

  function formatMetric(key, value) {
    if (value == null) return "–";
    if (PERCENT.has(key)) return `${number(value)}%`;
    if (key === "person_score") return number(value, 2);
    if (key === "nps") return `${value > 0 ? "+" : ""}${number(value, 0)}`;
    return number(value, 0);
  }

  function metricLabel(key) {
    const labels = t().metrics;
    return labels[`${key}_${state.role}`] || labels[key] || key;
  }

  function monthLabel(cycle, style = "long") {
    const [year, month] = cycle.split("-").map(Number);
    const date = new Date(Date.UTC(year, month - 1, 1));
    return new Intl.DateTimeFormat(t().locale, { month: style, year: "numeric", timeZone: "UTC" }).format(date);
  }

  function syncUrl() {
    const next = new URLSearchParams(window.location.search);
    next.set("cycle", state.cycle);
    next.set("scope", state.scope);
    next.set("role", state.role);
    if (state.lang === "en") next.set("lang", "en");
    else next.delete("lang");
    window.history.replaceState(null, "", `${window.location.pathname}?${next}`);
  }

  function renderStatic() {
    const text = t();
    document.documentElement.lang = state.lang === "en" ? "en" : "pt-BR";
    document.querySelectorAll("[data-i18n]").forEach((node) => {
      node.textContent = text[node.dataset.i18n];
    });
    document.querySelectorAll("[data-i18n-html]").forEach((node) => {
      node.innerHTML = text[node.dataset.i18nHtml];
    });
    $("#controles").setAttribute("aria-label", text.filters);
    $("#escopo").setAttribute("aria-label", text.period);
    $("#papel").setAttribute("aria-label", text.team);
    $("#kpis").setAttribute("aria-label", text.kpisLabel);
    $(".marca").setAttribute("aria-label", text.brandLabel);
    const toggle = $("#idioma");
    toggle.textContent = text.switchTo;
    toggle.setAttribute("aria-label", text.switchLabel);
  }

  function renderControls() {
    const select = $("#ciclo");
    select.replaceChildren(
      ...DATA.cycles.map((cycle) => el("option", { value: cycle, text: monthLabel(cycle) }))
    );
    select.value = state.cycle;
    for (const group of ["#escopo", "#papel"]) {
      const current = group === "#escopo" ? state.scope : state.role;
      $(group).querySelectorAll("button").forEach((button) => {
        button.setAttribute("aria-pressed", String(button.dataset.valor === current));
      });
    }
  }

  function delta(current, previous, unit) {
    if (current == null || previous == null) return null;
    const change = current - previous;
    if (Math.abs(change) < 0.05) return el("span", { class: "delta", text: `= ${t().versus}` });
    const sign = change > 0 ? "+" : "−";
    return el("span", {
      class: `delta ${change > 0 ? "sobe" : "desce"}`,
      text: `${sign}${number(Math.abs(change))}${unit} ${t().versus}`,
    });
  }

  function renderKpis(period, previous) {
    const text = t();
    const values = period.overall[state.scope];
    const before = state.scope === "month" && previous ? previous.overall.month : null;
    const footers = {
      nps: text.answers(values.nps.samples),
      csat: text.answers(values.csat.samples),
      response_rate: text.surveys(values.response_rate.samples),
      nrr: text.accounts(values.nrr.samples),
    };
    $("#kpis").replaceChildren(
      ...Object.keys(text.kpi).map((key) => {
        const value = values[key].value;
        const unit = key === "nps" ? "" : " p.p.";
        const change = before ? delta(value, before[key].value, unit) : el("span", { text: text.yearSoFar });
        return el("article", { class: "kpi" }, [
          el("p", { class: "kpi-rotulo", text: text.kpi[key] }),
          el("p", { class: "kpi-valor", text: formatMetric(key, value) }),
          el("p", { class: "kpi-rodape" }, [el("span", { text: footers[key] }), change]),
        ]);
      })
    );
  }

  function renderRanking(entries, label) {
    const text = t();
    $("#nota-escopo").textContent = state.scope === "month" ? text.noteMonth(label) : text.noteYtd(label);

    const podium = entries.filter((entry) => entry.rank <= 3).slice(0, 3);
    $("#podio").replaceChildren(
      ...podium.map((entry, index) =>
        el("li", { class: `degrau p${index + 1}`, style: `--i:${index}` }, [
          el("span", { class: "degrau-posicao", text: state.lang === "pt" ? `${entry.rank}º` : `${entry.rank}` }),
          el("p", { class: "degrau-nome", text: entry.name }),
          el("p", { class: "degrau-pontos" }, [
            el("strong", { text: number(entry.points, 0) }),
            ` / ${number(entry.max_points, 0)} ${text.points}`,
          ]),
        ])
      )
    );

    $("#ranking").replaceChildren(
      ...entries.map((entry, index) => {
        const share = entry.max_points ? entry.points / entry.max_points : 0;
        const segments = entry.metrics
          .filter((metric) => metric.points > 0)
          .map((metric) =>
            el("span", {
              title: `${metricLabel(metric.key)}: ${metric.points}`,
              style: `flex:${metric.points} 0 0;background:${COLORS[metric.key]}`,
            })
          );
        const chips = entry.metrics.map((metric) =>
          el("li", { class: `chip${metric.counted ? "" : " sem-dados"}`, style: `--cor:${COLORS[metric.key]}` }, [
            el("i", { "aria-hidden": "true" }),
            `${metricLabel(metric.key)} ${metric.counted ? formatMetric(metric.key, metric.value) : text.noData}`,
            el("b", { text: ` · ${metric.points}` }),
          ])
        );
        return el("li", { class: "linha", style: `--i:${Math.min(index, 10)}` }, [
          el("span", { class: "linha-posicao", text: entry.rank }),
          el("span", { class: "linha-nome", text: entry.name }),
          el("span", { class: "linha-pontos" }, [
            el("strong", { text: number(entry.points, 0) }),
            ` / ${number(entry.max_points, 0)}`,
          ]),
          el("div", { class: "barra", "aria-hidden": "true" }, [
            el("div", { class: "preenchimento", style: `--p:${share.toFixed(4)}` }, segments),
          ]),
          el("ul", { class: "chips" }, chips),
        ]);
      })
    );
  }

  function renderChart() {
    const text = t();
    const cycles = DATA.cycles;
    const width = 320;
    const height = 170;
    const pad = { top: 12, right: 10, bottom: 22, left: 28 };
    const x = (index) => pad.left + (index * (width - pad.left - pad.right)) / Math.max(cycles.length - 1, 1);
    const y = (value) => pad.top + ((100 - Math.max(0, Math.min(100, value))) * (height - pad.top - pad.bottom)) / 100;
    const line = (key) =>
      cycles
        .map((cycle, index) => {
          const value = DATA.periods[cycle].overall.month[key].value;
          return value == null ? null : `${x(index).toFixed(1)},${y(value).toFixed(1)}`;
        })
        .filter(Boolean)
        .join(" ");
    const selected = cycles.indexOf(state.cycle);
    const grid = [0, 50, 100]
      .map(
        (value) =>
          `<line class="eixo" x1="${pad.left}" x2="${width - pad.right}" y1="${y(value)}" y2="${y(value)}"/>` +
          `<text x="${pad.left - 6}" y="${y(value) + 3}" text-anchor="end">${value}</text>`
      )
      .join("");
    const ticks = cycles
      .map((cycle, index) =>
        index % 2 === 0 || index === cycles.length - 1
          ? `<text x="${x(index)}" y="${height - 6}" text-anchor="middle">${monthLabel(cycle, "short").slice(0, 3)}</text>`
          : ""
      )
      .join("");
    const marker =
      selected >= 0
        ? `<line class="eixo" x1="${x(selected)}" x2="${x(selected)}" y1="${pad.top}" y2="${height - pad.bottom}" stroke-dasharray="3 3"/>`
        : "";
    const label = monthLabel(state.cycle);
    $("#grafico").innerHTML =
      `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${text.chart(label)}">` +
      grid +
      ticks +
      marker +
      `<polyline class="serie" stroke="${COLORS.csat}" points="${line("csat")}"/>` +
      `<polyline class="serie" stroke="${COLORS.nps}" points="${line("nps")}"/>` +
      `</svg>` +
      `<ul class="legenda"><li style="--cor:${COLORS.csat}"><i></i>CSAT</li>` +
      `<li style="--cor:${COLORS.nps}"><i></i>NPS</li></ul>`;
  }

  function renderRules() {
    const text = t();
    $("#regras").replaceChildren(
      ...DATA.rules[state.role].map((rule) =>
        el("li", { style: `--cor:${COLORS[rule.key]}` }, [
          el("i", { "aria-hidden": "true" }),
          el("span", { text: metricLabel(rule.key) }),
          el("span", { text: `${rule.max_points} ${text.points} ${text.perMonth}` }),
        ])
      )
    );
  }

  function render({ announce = false } = {}) {
    const period = DATA.periods[state.cycle];
    const index = DATA.cycles.indexOf(state.cycle);
    const previous = index > 0 ? DATA.periods[DATA.cycles[index - 1]] : null;
    const label = monthLabel(state.cycle);
    renderControls();
    renderKpis(period, previous);
    renderRanking(period[state.scope][state.role], label);
    renderChart();
    renderRules();
    syncUrl();
    if (announce) {
      const text = t();
      const scope = state.scope === "month" ? text.scopeMonth : text.scopeYtd;
      const team = state.role === "account_manager" ? text.managers : text.social;
      $("#anuncio").textContent = text.announce(label, scope.toLowerCase(), team.toLowerCase());
    }
  }

  function start() {
    if (params.get("embed") === "1") document.documentElement.classList.add("embed");
    renderStatic();
    if (!DATA || !Array.isArray(DATA.cycles) || DATA.cycles.length === 0) {
      $(".grade").replaceChildren(el("p", { class: "aviso-vazio" }));
      $(".aviso-vazio").innerHTML = t().empty;
      $("#controles").hidden = true;
      return;
    }
    const wanted = params.get("cycle");
    state.cycle = DATA.cycles.includes(wanted) ? wanted : DATA.cycles[DATA.cycles.length - 1];

    $("#ciclo").addEventListener("change", (event) => {
      state.cycle = event.target.value;
      render({ announce: true });
    });
    $("#escopo").addEventListener("click", (event) => {
      const button = event.target.closest("button[data-valor]");
      if (!button || button.dataset.valor === state.scope) return;
      state.scope = button.dataset.valor;
      render({ announce: true });
    });
    $("#papel").addEventListener("click", (event) => {
      const button = event.target.closest("button[data-valor]");
      if (!button || button.dataset.valor === state.role) return;
      state.role = button.dataset.valor;
      render({ announce: true });
    });
    $("#idioma").addEventListener("click", () => {
      state.lang = state.lang === "en" ? "pt" : "en";
      renderStatic();
      render();
    });
    render();
  }

  start();
})();
