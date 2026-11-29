document.addEventListener("DOMContentLoaded", () => {
  const API_BASE = window.location.protocol === "file:" ? "http://127.0.0.1:8000" : "";
  const STORAGE_USER_KEY = "sentinela_user_v1";

  function createEl(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function getStoredUser() {
    try {
      const raw = localStorage.getItem(STORAGE_USER_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      const idNum = Number(parsed?.id);
      if (!parsed || !Number.isInteger(idNum) || idNum <= 0) {
        localStorage.removeItem(STORAGE_USER_KEY);
        return null;
      }
      return { ...parsed, id: idNum };
    } catch {
      return null;
    }
  }

  function setStoredUser(user) {
    localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(user));
  }

  function clearStoredUser() {
    localStorage.removeItem(STORAGE_USER_KEY);
  }

  async function apiFetch(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    if (options.body && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    try {
      const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
      const data = await response.json().catch(() => null);
      return { ok: response.ok, status: response.status, data };
    } catch {
      return { ok: false, status: 0, data: null };
    }
  }

  function extractApiError(data, fallback) {
    if (!data) return fallback;
    if (typeof data.detail === "string" && data.detail.trim()) return data.detail;
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0];
      return first?.msg || first?.message || fallback;
    }
    return fallback;
  }

  function formatDatePtBr(isoString) {
    if (!isoString) return "Data indisponível";
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return String(isoString);

    const now = new Date();
    const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const startDate = new Date(date.getFullYear(), date.getMonth(), date.getDate());
    const diffDays = Math.round((startToday - startDate) / 86400000);
    const timeStr = date.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

    if (diffDays === 0) return `Hoje, ${timeStr}`;
    if (diffDays === 1) return `Ontem, ${timeStr}`;
    return date.toLocaleDateString("pt-BR");
  }

  // 1. Menu Mobile
  const navbar = document.getElementById("navbar");
  const navToggle = document.querySelector(".nav-toggle");
  const navMenu = document.getElementById("nav-menu");

  if (navbar && navToggle && navMenu) {
    navToggle.addEventListener("click", () => {
      const isOpen = navbar.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", String(isOpen));
    });

    navMenu.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        navbar.classList.remove("is-open");
        navToggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  // 2. Ano atual no rodapé
  const yearEl = document.getElementById("year");
  if (yearEl) {
    yearEl.textContent = String(new Date().getFullYear());
  }

  // 3. Cenários do Inspetor Interativo
  const CASES = {
    correios: {
      isWhatsapp: false,
      avatar: "SMS",
      number: "+55 11 94012-····",
      channel: "Mensagem de texto · Número desconhecido",
      time: "14:22",
      messageHtml:
        'Correios: seu pacote foi barrado na alfândega. Pague a ' +
        '<mark class="msg-mark" data-signal="1" tabindex="0">taxa de liberação de R$ 7,43</mark> ' +
        '<mark class="msg-mark" data-signal="2" tabindex="0">ainda hoje para não voltar ao remetente</mark>: ' +
        '<mark class="msg-mark msg-mark--danger" data-signal="3" tabindex="0">correios-reentrega<wbr>.top<wbr>/rastreio</mark>',
      extractedLabel: "Link encontrado na mensagem",
      extractedHtml: "https://correios-reentrega<wbr>.top<wbr>/rastreio",
      pill: "Risco alto",
      count: "3 sinais de golpe encontrados",
      alerts: [
        {
          id: "1",
          type: "warn",
          icon: "!",
          tag: "Atenção",
          title: "Taxa pequena para roubar cartão",
          desc: "Golpistas cobram centavos ou poucos reais só para fazer você digitar os dados do cartão de crédito."
        },
        {
          id: "2",
          type: "warn",
          icon: "!",
          tag: "Atenção",
          title: "Pressão para pagar no mesmo dia",
          desc: "A ameaça de devolver a encomenda serve para apressar você antes de conferir no site oficial."
        },
        {
          id: "3",
          type: "danger",
          icon: "✕",
          tag: "Grave",
          title: "Site falso imitando os Correios",
          desc: 'Usa o nome dos Correios com final ".top". O único endereço oficial é correios.com.br.'
        },
        {
          id: null,
          type: "safe",
          icon: "✓",
          tag: "Sem alerta",
          title: "Link aberto, sem encurtador",
          desc: "O endereço não usa encurtadores como bit.ly, o que permite ver de cara que o site não é oficial."
        }
      ]
    },

    pix: {
      isWhatsapp: true,
      avatar: "WA",
      number: "+55 21 99814-····",
      channel: "WhatsApp · Número fora dos seus contatos",
      time: "18:47",
      messageHtml:
        'Oi mãe, <mark class="msg-mark" data-signal="1" tabindex="0">meu celular caiu na água e tô com esse número provisório</mark>. ' +
        'Meu app do banco travou o reconhecimento facial, consegue pagar um boleto <mark class="msg-mark" data-signal="2" tabindex="0">agora antes das 19h pra não vencer</mark>? ' +
        'Faz um Pix de R$ 1.480 na chave <mark class="msg-mark msg-mark--danger" data-signal="3" tabindex="0">e84a91c0-4f2b-····-b91d</mark>, amanhã cedo te devolvo.',
      extractedLabel: "Chave Pix informada na conversa",
      extractedHtml: "e84a91c0-4f2b-49d1-a702-98c120f4b91d",
      pill: "Risco alto",
      count: "3 sinais de golpe encontrados",
      alerts: [
        {
          id: "1",
          type: "warn",
          icon: "!",
          tag: "Atenção",
          title: "Desculpa de celular quebrado e número novo",
          desc: "História clássica para explicar por que a mensagem veio de outro número e evitar que você ligue."
        },
        {
          id: "2",
          type: "warn",
          icon: "!",
          tag: "Atenção",
          title: "App do banco travado bem na hora de vencer",
          desc: "Junta um problema conveniente no aplicativo com um prazo curto para fazer você pagar sem checar."
        },
        {
          id: "3",
          type: "danger",
          icon: "✕",
          tag: "Grave",
          title: "Chave Pix aleatória em nome de desconhecido",
          desc: "A chave esconde o CPF na conversa. Quando abrir seu banco, verá o nome de um estranho como recebedor."
        }
      ]
    },

    banco: {
      isWhatsapp: false,
      avatar: "285",
      number: "28509",
      channel: "SMS automático · Remetente genérico",
      time: "10:45",
      messageHtml:
        'COMPRA APROVADA: <mark class="msg-mark" data-signal="1" tabindex="0">R$ 3.890,00 em MAGAZINE ONLINE às 10:44</mark>. ' +
        'Não reconhece? <mark class="msg-mark" data-signal="2" tabindex="0">Cancele em até 15 minutos</mark> ' +
        'acessando: <mark class="msg-mark msg-mark--danger" data-signal="3" tabindex="0">seguranca-app<wbr>.central-cliente<wbr>.click<wbr>/estorno</mark>',
      extractedLabel: "Link encontrado na mensagem",
      extractedHtml: "https://seguranca-app<wbr>.central-cliente<wbr>.click<wbr>/estorno",
      pill: "Risco alto",
      count: "3 sinais de golpe encontrados",
      alerts: [
        {
          id: "1",
          type: "warn",
          icon: "!",
          tag: "Atenção",
          title: "Compra falsa de valor alto para assustar",
          desc: "Inventam um gasto caro em loja genérica para você entrar em pânico antes de abrir o aplicativo do banco."
        },
        {
          id: "2",
          type: "warn",
          icon: "!",
          tag: "Atenção",
          title: "Prazo falso de 15 minutos para cancelar",
          desc: "Bancos nunca dão prazo de minutos por SMS nem mandam link externo para contestar compra no cartão."
        },
        {
          id: "3",
          type: "danger",
          icon: "✕",
          tag: "Grave",
          title: "Endereço disfarçado com a palavra 'segurança'",
          desc: 'Apesar do começo "seguranca-app", o site verdadeiro é "central-cliente.click", que não pertence a banco nenhum.'
        },
        {
          id: null,
          type: "safe",
          icon: "✓",
          tag: "Sem alerta",
          title: "Cadeado HTTPS não significa site seguro",
          desc: "Qualquer golpista consegue colocar cadeado HTTPS de graça hoje em dia. Isso não prova que o site é do banco."
        }
      ]
    }
  };

  // 4. Sincronia entre trechos da mensagem e sinais ao lado
  const inspector = document.getElementById("inspetor");
  const panel = document.getElementById("inspector-panel");
  const tabs = document.querySelectorAll(".case-tab");
  const phoneCard = document.getElementById("phone-card");
  const senderAvatar = document.getElementById("sender-avatar");
  const senderNumber = document.getElementById("sender-number");
  const senderChannel = document.getElementById("sender-channel");
  const messageTime = document.getElementById("message-time");
  const evMessage = document.getElementById("ev-message");
  const extractedLabel = document.getElementById("extracted-label");
  const extractedValue = document.getElementById("extracted-value");
  const riskPill = document.getElementById("risk-pill");
  const analysisCount = document.getElementById("analysis-count");
  const alertList = document.getElementById("alert-list");

  let pinnedSignal = null;

  function setHighlight(signalId) {
    if (!inspector) return;

    if (!signalId) {
      inspector.setAttribute("data-highlighting", "false");
      inspector.querySelectorAll(".is-active").forEach((el) => el.classList.remove("is-active"));
      return;
    }

    inspector.setAttribute("data-highlighting", "true");
    inspector.querySelectorAll("[data-signal]").forEach((el) => {
      el.classList.toggle("is-active", el.getAttribute("data-signal") === String(signalId));
    });
  }

  function bindSignals() {
    if (!inspector) return;
    const nodes = inspector.querySelectorAll("[data-signal]");

    nodes.forEach((node) => {
      const sig = node.getAttribute("data-signal");

      node.addEventListener("mouseenter", () => {
        if (!pinnedSignal) setHighlight(sig);
      });

      node.addEventListener("mouseleave", () => {
        if (!pinnedSignal) setHighlight(null);
      });

      node.addEventListener("focus", () => {
        setHighlight(sig);
      });

      node.addEventListener("blur", () => {
        if (!pinnedSignal) setHighlight(null);
      });

      node.addEventListener("click", (e) => {
        e.stopPropagation();
        pinnedSignal = pinnedSignal === sig ? null : sig;
        setHighlight(pinnedSignal);
      });

      node.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          pinnedSignal = pinnedSignal === sig ? null : sig;
          setHighlight(pinnedSignal);
        }
      });
    });
  }

  document.addEventListener("click", () => {
    if (pinnedSignal) {
      pinnedSignal = null;
      setHighlight(null);
    }
  });

  function switchCase(caseKey, activeTab) {
    const data = CASES[caseKey];
    if (!data || !panel) return;

    pinnedSignal = null;
    setHighlight(null);

    tabs.forEach((t) => t.setAttribute("aria-selected", String(t === activeTab)));
    panel.setAttribute("aria-labelledby", activeTab.id);
    panel.classList.add("is-switching");

    window.setTimeout(() => {
      phoneCard.classList.toggle("phone-card--whatsapp", data.isWhatsapp);
      senderAvatar.textContent = data.avatar;
      senderNumber.textContent = data.number;
      senderChannel.textContent = data.channel;
      messageTime.textContent = data.time;
      evMessage.innerHTML = data.messageHtml;
      extractedLabel.textContent = data.extractedLabel;
      extractedValue.innerHTML = data.extractedHtml;
      riskPill.textContent = data.pill;
      analysisCount.textContent = data.count;

      alertList.innerHTML = data.alerts
        .map((a) => {
          const sigAttr = a.id ? `data-signal="${a.id}" tabindex="0"` : "";
          return `
            <li class="alert-row alert-row--${a.type}" ${sigAttr}>
              <span class="alert-dot" aria-hidden="true">${a.icon}</span>
              <div class="alert-body">
                <div class="alert-top">
                  <span class="alert-title">${a.title}</span>
                  <span class="alert-tag">${a.tag}</span>
                </div>
                <p class="alert-desc">${a.desc}</p>
              </div>
            </li>`;
        })
        .join("");

      bindSignals();
      panel.classList.remove("is-switching");
    }, 90);
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => {
      switchCase(tab.getAttribute("data-case"), tab);
    });

    tab.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      e.preventDefault();
      const dir = e.key === "ArrowRight" ? 1 : -1;
      const next = tabs[(index + dir + tabs.length) % tabs.length];
      next.focus();
      switchCase(next.getAttribute("data-case"), next);
    });
  });

  bindSignals();

  // 5. Filtro por canal na seção "Golpes comuns"
  const filterBtns = document.querySelectorAll(".filter-btn");
  const scamItems = document.querySelectorAll(".scam-item");

  filterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const selected = btn.getAttribute("data-filter");

      filterBtns.forEach((b) => b.classList.toggle("is-active", b === btn));

      scamItems.forEach((item) => {
        const match = selected === "todos" || item.getAttribute("data-category") === selected;
        item.hidden = !match;
      });
    });
  });

  // 6. Lógica da página Analisar (analisar.html)
  const analyzeForm = document.getElementById("analyze-form");
  if (analyzeForm) {
    const msgInput = document.getElementById("mensagem");
    const linkInput = document.getElementById("link");
    const charCounter = document.getElementById("char-counter");
    const formError = document.getElementById("form-error");
    const submitBtn = document.getElementById("analyze-submit");
    const submitLabel = submitBtn.querySelector(".btn-label");
    const apiErrorCard = document.getElementById("api-error");
    const retryBtn = document.getElementById("retry-analyze-btn");

    const resultCard = document.getElementById("analyze-result");
    const resultBadge = document.getElementById("result-badge");
    const resultType = document.getElementById("result-type");
    const resultScoreValue = document.getElementById("result-score-value");
    const riskMeterFill = document.getElementById("risk-meter-fill");
    const resultJustificativa = document.getElementById("result-justificativa");
    const resultIndicators = document.getElementById("result-indicators");
    const resultRecomendacao = document.getElementById("result-recomendacao");
    const exampleBtns = document.querySelectorAll(".example-btn");

    const SAMPLES = {
      correios: {
        mensagem:
          "Correios: seu pacote foi barrado na alfândega. Pague a taxa de liberação de R$ 7,43 ainda hoje para não voltar ao remetente.",
        link: "https://correios-reentrega.top/rastreio"
      },
      pix: {
        mensagem:
          "Oi mãe, meu celular caiu na água e tô com esse número provisório. Meu app do banco travou, consegue pagar um boleto agora antes das 19h? Faz um Pix de R$ 1.480 na chave e84a91c0-4f2b-49d1-a702-98c120f4b91d, amanhã cedo te devolvo.",
        link: ""
      },
      seguro: {
        mensagem:
          "Sua fatura mensal de energia elétrica já está disponível para consulta na área do cliente. Caso já tenha pago, desconsidere este aviso.",
        link: "https://www.enel.com.br"
      }
    };

    const BADGE_LABELS = {
      critico: "Risco crítico",
      alto: "Risco alto",
      medio: "Risco médio",
      baixo: "Risco baixo"
    };

    function updateCounter() {
      const len = msgInput.value.length;
      charCounter.textContent = `${len} / 1000`;
      charCounter.classList.toggle("is-limit", len >= 900);
    }

    msgInput.addEventListener("input", () => {
      updateCounter();
      formError.hidden = true;
    });

    linkInput.addEventListener("input", () => {
      formError.hidden = true;
    });

    exampleBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-sample");
        const sample = SAMPLES[key];
        if (!sample) return;

        msgInput.value = sample.mensagem;
        linkInput.value = sample.link;
        updateCounter();
        formError.hidden = true;
        apiErrorCard.hidden = true;

        exampleBtns.forEach((b) => b.classList.toggle("is-active", b === btn));
      });
    });

    function formatScamType(raw) {
      const text = String(raw || "Análise concluída").replace(/_/g, " ").trim();
      if (!text) return "Análise concluída";
      return text.charAt(0).toUpperCase() + text.slice(1);
    }

    function setLoading(isLoading) {
      submitBtn.disabled = isLoading;
      submitBtn.classList.toggle("is-loading", isLoading);
      submitLabel.textContent = isLoading ? "Analisando..." : "Analisar agora";
    }

    function renderResult(data) {
      const level = data.risk_level || data.nivel_risco || "baixo";
      const score = Number(data.indice_risco ?? 0);
      resultBadge.textContent = BADGE_LABELS[level] || "Análise concluída";
      resultBadge.setAttribute("data-level", level);
      resultType.textContent = formatScamType(data.tipo_golpe);
      resultScoreValue.textContent = `${score}/100`;

      riskMeterFill.setAttribute("data-level", level);
      riskMeterFill.style.width = "0%";

      resultJustificativa.textContent = data.justificativa || "";
      resultRecomendacao.textContent = data.recomendacao || "";

      const indicadores = Array.isArray(data.indicadores) ? data.indicadores : [];
      resultIndicators.replaceChildren(
        ...indicadores.map((item) => {
          const desc = typeof item === "string" ? item : item?.descricao || item?.tipo || "";
          const icon = level === "baixo" ? "✓" : level === "medio" ? "!" : "✕";
          const li = createEl("li");
          const iconSpan = createEl("span", `ind-icon ind-icon--${level}`, icon);
          iconSpan.setAttribute("aria-hidden", "true");
          li.append(iconSpan, createEl("span", null, desc));
          return li;
        })
      );

      resultCard.hidden = false;
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          riskMeterFill.style.width = `${score}%`;
        });
      });

      resultCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    async function runAnalysis() {
      const mensagem = msgInput.value.trim();
      let link = linkInput.value.trim();

      if (!mensagem && !link) {
        formError.textContent = "Cole o texto da mensagem ou informe um link antes de analisar.";
        formError.hidden = false;
        msgInput.focus();
        return;
      }

      if (link && !/^https?:\/\//i.test(link)) {
        link = `https://${link}`;
      }

      formError.hidden = true;
      apiErrorCard.hidden = true;
      resultCard.hidden = true;
      setLoading(true);

      const storedUser = getStoredUser();
      const payload = {
        mensagem: mensagem || link.slice(0, 1000),
        link: link || null,
        user_id: storedUser ? storedUser.id : null
      };

      let res = await apiFetch("/analisar", {
        method: "POST",
        body: JSON.stringify(payload)
      });

      if (!res.ok && res.status === 404 && payload.user_id !== null) {
        clearStoredUser();
        res = await apiFetch("/analisar", {
          method: "POST",
          body: JSON.stringify({ ...payload, user_id: null })
        });
      }

      setLoading(false);

      if (res.ok && res.data) {
        renderResult(res.data);
        return;
      }

      if (res.status === 503 || res.status === 0 || res.status >= 500) {
        const errorMsgEl = apiErrorCard.querySelector("p");
        if (errorMsgEl) {
          errorMsgEl.textContent = extractApiError(
            res.data,
            "O serviço de verificação está temporariamente indisponível. Tente novamente em instantes."
          );
        }
        apiErrorCard.hidden = false;
        apiErrorCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
        return;
      }

      formError.textContent = extractApiError(
        res.data,
        "Verifique os dados informados (mensagem ou link inválido)."
      );
      formError.hidden = false;
    }

    analyzeForm.addEventListener("submit", (e) => {
      e.preventDefault();
      runAnalysis();
    });

    retryBtn.addEventListener("click", () => {
      apiErrorCard.hidden = true;
      if (msgInput.value.trim() || linkInput.value.trim()) {
        runAnalysis();
      } else {
        msgInput.focus();
      }
    });

    // Preenche caso venha com ?q= na URL
    const params = new URLSearchParams(window.location.search);
    const q = params.get("q");
    if (q) {
      msgInput.value = q.slice(0, 1000);
      updateCounter();
    }
  }

  // 7. Lógica da página Alertas (alertas.html)
  const alertsApp = document.getElementById("alerts-app");
  if (alertsApp) {
    const skeleton = document.getElementById("alerts-skeleton");
    const stage = document.getElementById("alerts-stage");
    const emptyState = document.getElementById("alerts-empty");
    const emptyTitle = emptyState ? emptyState.querySelector("h2") : null;
    const emptyDesc = emptyState ? emptyState.querySelector("p") : null;
    const resetFilterBtn = document.getElementById("reset-alerts-filter");
    const tabBtns = document.querySelectorAll(".alerts-tab");
    const originBtns = document.querySelectorAll(".origin-filter .filter-btn");
    const statAnalises = document.getElementById("stat-analises");
    const statDenuncias = document.getElementById("stat-denuncias");
    const statAtivos = document.getElementById("stat-ativos");

    const RISK_LABELS = {
      critico: "Crítico",
      alto: "Alto",
      medio: "Médio",
      baixo: "Baixo",
      nao_avaliado: "Não avaliado"
    };

    const ORIGIN_LABELS = {
      analise: "Análise",
      denuncia: "Denúncia"
    };

    let alertsFeed = null;
    let currentTab = "ativos";
    let currentOrigin = "todos";
    let isReady = false;

    function buildCardElement(item) {
      const risco = item.nivel_risco || "nao_avaliado";
      const origem = item.origem || "analise";
      const dataFmt = formatDatePtBr(item.criado_em);

      const card = createEl("article", "alert-card");

      const top = createEl("div", "alert-card__top");
      const badges = createEl("div", "alert-card__badges");
      const riskBadge = createEl("span", "risk-badge", RISK_LABELS[risco] || risco);
      riskBadge.setAttribute("data-level", risco);
      const originTag = createEl("span", "origin-tag", ORIGIN_LABELS[origem] || origem);
      badges.append(riskBadge, originTag);
      top.append(badges, createEl("span", "alert-card__date", dataFmt));

      const body = createEl("div", "alert-card__body");
      body.append(
        createEl("h3", "alert-card__title", item.titulo),
        createEl("p", "alert-card__desc", item.descricao)
      );

      const footer = createEl("div", "alert-card__footer");
      footer.append(createEl("span", "alert-card__cat", item.categoria));

      card.append(top, body, footer);
      return card;
    }

    function filterByOrigin(list) {
      if (!Array.isArray(list)) return [];
      return list.filter((item) => currentOrigin === "todos" || item.origem === currentOrigin);
    }

    function renderAlerts(animate = true) {
      if (!isReady || !alertsFeed) return;

      let hasContent = false;
      if (currentTab === "categoria") {
        const groups = (alertsFeed.por_categoria || [])
          .map((group) => ({
            categoria: group.categoria,
            itens: filterByOrigin(group.itens)
          }))
          .filter((group) => group.itens.length > 0);
        hasContent = groups.length > 0;
      } else if (currentTab === "historico") {
        hasContent = filterByOrigin(alertsFeed.historico).length > 0;
      } else {
        hasContent = filterByOrigin(alertsFeed.ativos).length > 0;
      }

      if (!hasContent) {
        stage.hidden = true;
        if (emptyTitle) emptyTitle.textContent = "Nenhum alerta encontrado para esse filtro";
        if (emptyDesc) emptyDesc.textContent = "Não há registros que combinem a aba selecionada com essa origem no momento.";
        emptyState.hidden = false;
        return;
      }

      emptyState.hidden = true;
      stage.hidden = false;

      if (animate) {
        stage.classList.add("is-switching");
      }

      const paint = () => {
        if (currentTab === "categoria") {
          const groups = (alertsFeed.por_categoria || [])
            .map((group) => ({
              categoria: group.categoria,
              itens: filterByOrigin(group.itens)
            }))
            .filter((group) => group.itens.length > 0);

          stage.replaceChildren(
            ...groups.map((group) => {
              const countLabel = group.itens.length === 1 ? "1 alerta" : `${group.itens.length} alertas`;
              const groupEl = createEl("div", "category-group");
              const head = createEl("div", "category-group__head");
              head.append(
                createEl("h2", null, group.categoria),
                createEl("span", "category-group__count", countLabel)
              );
              const grid = createEl("div", "alerts-grid");
              grid.append(...group.itens.map(buildCardElement));
              groupEl.append(head, grid);
              return groupEl;
            })
          );
        } else {
          const items = currentTab === "historico"
            ? filterByOrigin(alertsFeed.historico)
            : filterByOrigin(alertsFeed.ativos);
          const grid = createEl("div", "alerts-grid");
          grid.append(...items.map(buildCardElement));
          stage.replaceChildren(grid);
        }

        stage.classList.remove("is-switching");
      };

      if (animate) {
        window.setTimeout(paint, 110);
      } else {
        paint();
      }
    }

    tabBtns.forEach((btn, index) => {
      btn.addEventListener("click", () => {
        currentTab = btn.getAttribute("data-tab");
        tabBtns.forEach((b) => b.setAttribute("aria-selected", String(b === btn)));
        renderAlerts(true);
      });

      btn.addEventListener("keydown", (e) => {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        e.preventDefault();
        const dir = e.key === "ArrowRight" ? 1 : -1;
        const next = tabBtns[(index + dir + tabBtns.length) % tabBtns.length];
        next.focus();
        currentTab = next.getAttribute("data-tab");
        tabBtns.forEach((b) => b.setAttribute("aria-selected", String(b === next)));
        renderAlerts(true);
      });
    });

    originBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        currentOrigin = btn.getAttribute("data-origin");
        originBtns.forEach((b) => b.classList.toggle("is-active", b === btn));
        renderAlerts(true);
      });
    });

    if (resetFilterBtn) {
      resetFilterBtn.addEventListener("click", () => {
        currentTab = "ativos";
        currentOrigin = "todos";
        tabBtns.forEach((b) => b.setAttribute("aria-selected", String(b.getAttribute("data-tab") === "ativos")));
        originBtns.forEach((b) => b.classList.toggle("is-active", b.getAttribute("data-origin") === "todos"));
        renderAlerts(true);
      });
    }

    (async () => {
      const res = await apiFetch("/alertas/dados");
      skeleton.hidden = true;

      if (!res.ok || !res.data) {
        if (statAnalises) statAnalises.textContent = "—";
        if (statDenuncias) statDenuncias.textContent = "—";
        if (statAtivos) statAtivos.textContent = "—";
        if (emptyTitle) emptyTitle.textContent = "Não foi possível carregar os alertas";
        if (emptyDesc) emptyDesc.textContent = extractApiError(res.data, "Erro ao conectar com o servidor. Tente atualizar a página.");
        emptyState.hidden = false;
        return;
      }

      alertsFeed = res.data;
      if (statAnalises) statAnalises.textContent = Number(alertsFeed.total_analises ?? 0).toLocaleString("pt-BR");
      if (statDenuncias) statDenuncias.textContent = Number(alertsFeed.total_denuncias ?? 0).toLocaleString("pt-BR");
      if (statAtivos) statAtivos.textContent = Number((alertsFeed.ativos || []).length).toLocaleString("pt-BR");

      isReady = true;
      renderAlerts(false);
    })();
  }

  // 8. Lógica da página Denunciar (denunciar.html)
  const reportForm = document.getElementById("report-form");
  if (reportForm) {
    const scamTypeInput = document.getElementById("scam_type");
    const targetInput = document.getElementById("target_value");
    const categoryInput = document.getElementById("category");
    const stateInput = document.getElementById("state");
    const descInput = document.getElementById("description");
    const evidenceInput = document.getElementById("evidence_name");
    const anonymousInput = document.getElementById("anonymous");
    const descCounter = document.getElementById("report-char-counter");
    const reportError = document.getElementById("report-error");
    const reportSubmitBtn = document.getElementById("report-submit");
    const reportSubmitLabel = reportSubmitBtn.querySelector(".btn-label");

    const statusBanner = document.getElementById("report-status");
    const statusIcon = document.getElementById("report-status-icon");
    const statusTitle = document.getElementById("report-status-title");
    const statusDesc = document.getElementById("report-status-desc");

    function updateReportCounter() {
      const len = descInput.value.length;
      descCounter.textContent = `${len} / 2000`;
      descCounter.classList.toggle("is-limit", len >= 1800);
    }

    descInput.addEventListener("input", () => {
      updateReportCounter();
      reportError.hidden = true;
    });

    [scamTypeInput, targetInput, categoryInput, stateInput, evidenceInput].forEach((el) => {
      if (!el) return;
      el.addEventListener("input", () => {
        reportError.hidden = true;
      });
    });

    function setReportLoading(isLoading) {
      reportSubmitBtn.disabled = isLoading;
      reportSubmitBtn.classList.toggle("is-loading", isLoading);
      reportSubmitLabel.textContent = isLoading ? "Enviando..." : "Enviar denúncia";
    }

    function showStatusBanner(type, targetText, apiMessage) {
      statusBanner.classList.remove("status-banner--success", "status-banner--warn");

      if (type === "duplicate") {
        statusBanner.classList.add("status-banner--warn");
        statusIcon.textContent = "!";
        statusTitle.textContent = "Esse contato ou link já foi denunciado recentemente";
        statusDesc.textContent = apiMessage
          || (targetText
            ? `Já existe um registro ativo para "${targetText}". Sua confirmação ajuda a reforçar o alerta.`
            : "Já existe um registro recente para esse mesmo alvo.");
      } else {
        statusBanner.classList.add("status-banner--success");
        statusIcon.textContent = "✓";
        statusTitle.textContent = "Denúncia registrada com sucesso";
        statusDesc.textContent =
          apiMessage ||
          "Obrigado por colaborar. O relato passará por moderação antes de entrar no feed público de alertas.";
      }

      statusBanner.hidden = false;
      statusBanner.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    reportForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      statusBanner.hidden = true;

      const scamType = scamTypeInput.value.trim();
      const targetVal = targetInput.value.trim();
      const descVal = descInput.value.trim();

      if (!scamType) {
        reportError.textContent = "Selecione o tipo de golpe antes de enviar.";
        reportError.hidden = false;
        scamTypeInput.focus();
        return;
      }

      if (targetVal.length < 3) {
        reportError.textContent = "Informe o link, telefone ou chave Pix denunciada (mínimo 3 caracteres).";
        reportError.hidden = false;
        targetInput.focus();
        return;
      }

      if (descVal.length < 10) {
        reportError.textContent = "Descreva o ocorrido com pelo menos 10 caracteres.";
        reportError.hidden = false;
        descInput.focus();
        return;
      }

      reportError.hidden = true;
      setReportLoading(true);

      const payload = {
        scam_type: scamType,
        target_value: targetVal,
        category: categoryInput?.value.trim() || null,
        description: descVal,
        state: stateInput?.value.trim() || null,
        anonymous: anonymousInput ? anonymousInput.checked : true,
        evidence_name: evidenceInput?.value.trim() || null
      };

      const res = await apiFetch("/denunciar", {
        method: "POST",
        body: JSON.stringify(payload)
      });

      setReportLoading(false);

      if (res.ok && res.data) {
        if (res.data.duplicada) {
          showStatusBanner("duplicate", targetVal, res.data.message);
        } else {
          showStatusBanner("success", targetVal, res.data.message);
          reportForm.reset();
          if (anonymousInput) anonymousInput.checked = true;
          updateReportCounter();
        }
        return;
      }

      reportError.textContent = extractApiError(
        res.data,
        "Não foi possível enviar a denúncia agora. Tente novamente em instantes."
      );
      reportError.hidden = false;
    });
  }

  // 9. Lógica da página Educativo (educativo.html)
  const eduApp = document.getElementById("edu-app");
  if (eduApp) {
    const searchInput = document.getElementById("edu-search");
    const chips = eduApp.querySelectorAll(".edu-chips .filter-btn");
    const guides = eduApp.querySelectorAll(".guide");
    const countEl = document.getElementById("edu-count");
    const emptyEl = document.getElementById("edu-empty");
    const resetBtn = document.getElementById("edu-reset");

    let activeChannel = "todos";

    const normalize = (str) =>
      str.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");

    function applyGuideFilters() {
      const term = normalize(searchInput.value.trim());
      let visible = 0;

      guides.forEach((guide) => {
        const channelOk = activeChannel === "todos" || guide.dataset.channel === activeChannel;
        const haystack = normalize(`${guide.textContent} ${guide.dataset.keywords || ""}`);
        const termOk = !term || haystack.includes(term);
        const show = channelOk && termOk;
        guide.hidden = !show;
        if (show) visible += 1;
      });

      countEl.textContent = visible === 1 ? "1 guia" : `${visible} guias`;
      emptyEl.hidden = visible !== 0;
    }

    searchInput.addEventListener("input", applyGuideFilters);

    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        activeChannel = chip.dataset.channel;
        chips.forEach((c) => c.classList.toggle("is-active", c === chip));
        applyGuideFilters();
      });
    });

    resetBtn.addEventListener("click", () => {
      searchInput.value = "";
      activeChannel = "todos";
      chips.forEach((c) => c.classList.toggle("is-active", c.dataset.channel === "todos"));
      applyGuideFilters();
      searchInput.focus();
    });

    applyGuideFilters();
  }

  // 10. Lógica da página Minha Conta (conta.html)
  const accountApp = document.getElementById("account-app");
  if (accountApp) {
    const profileForm = document.getElementById("profile-form");
    const nomeInput = document.getElementById("nome");
    const emailInput = document.getElementById("email");
    const profileSubmitBtn = profileForm.querySelector('button[type="submit"]');
    const loginEmailBtn = document.getElementById("login-email-btn");
    const profileError = document.getElementById("profile-error");
    const profileErrorTitle = document.getElementById("profile-error-title");
    const profileErrorDesc = document.getElementById("profile-error-desc");

    const profileCard = document.getElementById("profile-card");
    const profileAvatar = document.getElementById("profile-avatar");
    const profileName = document.getElementById("profile-name");
    const profileEmail = document.getElementById("profile-email");
    const profileId = document.getElementById("profile-id");
    const logoutBtn = document.getElementById("logout-btn");

    const historyList = document.getElementById("history-list");
    const historyEmpty = document.getElementById("history-empty");
    const historyCount = document.getElementById("history-count");

    const RISK_TEXT = {
      critico: "Crítico",
      alto: "Alto",
      medio: "Médio",
      baixo: "Baixo"
    };

    function getInitials(name) {
      const parts = name.trim().split(/\s+/).filter(Boolean);
      if (parts.length === 0) return "SD";
      if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
      return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    }

    function showProfileError(title, desc) {
      profileErrorTitle.textContent = title;
      profileErrorDesc.textContent = desc;
      profileError.hidden = false;
    }

    function renderProfile() {
      const user = getStoredUser();
      if (user) {
        profileForm.hidden = true;
        profileCard.hidden = false;
        profileAvatar.textContent = getInitials(user.nome);
        profileName.textContent = user.nome;
        profileEmail.textContent = user.email;
        profileId.textContent = `ID: ${user.id}`;
      } else {
        profileForm.hidden = false;
        profileCard.hidden = true;
      }
    }

    function renderHistory(items = []) {
      const user = getStoredUser();

      if (!user || !Array.isArray(items) || !items.length) {
        historyList.hidden = true;
        historyEmpty.hidden = false;
        historyCount.textContent = user ? "0 registros salvos" : "Entre ou cadastre seu e-mail para ver seu histórico";
        return;
      }

      historyList.hidden = false;
      historyEmpty.hidden = true;
      historyCount.textContent = items.length === 1 ? "1 análise salva" : `${items.length} análises salvas`;

      historyList.replaceChildren(
        ...items.map((item) => {
          const detailId = `detail-${item.id}`;
          const linkOriginal = item.flags_json?.link_original || "";
          const resumo = item.flags_json?.justificativa || `Classificação: ${item.label}`;
          const tipoLabel = item.input_type === "text_url" ? "Texto + Link" : "Texto";
          const dataFmt = formatDatePtBr(item.created_at);

          const article = createEl("article", "history-item");
          article.id = `item-${item.id}`;

          const trigger = createEl("button", "history-item__trigger");
          trigger.type = "button";
          trigger.setAttribute("aria-expanded", "false");
          trigger.setAttribute("aria-controls", detailId);

          const metrics = createEl("span", "history-metrics");
          const riskBadge = createEl("span", "risk-badge", RISK_TEXT[item.risk_level] || item.risk_level);
          riskBadge.setAttribute("data-level", item.risk_level || "baixo");
          metrics.append(createEl("span", "history-score", `${Number(item.score ?? 0)}/100`), riskBadge);

          const chevron = createEl("span", "history-chevron");
          chevron.setAttribute("aria-hidden", "true");

          trigger.append(
            createEl("span", "history-date", dataFmt),
            createEl("span", "history-type", tipoLabel),
            createEl("span", "history-excerpt", item.content),
            metrics,
            chevron
          );

          const detail = createEl("div", "history-item__detail");
          detail.id = detailId;
          detail.hidden = true;

          const rowMsg = createEl("div", "history-detail-row");
          rowMsg.append(
            createEl("span", "history-detail-label", "Mensagem completa"),
            createEl("p", "history-detail-text", item.content)
          );
          detail.append(rowMsg);

          if (linkOriginal) {
            const rowLink = createEl("div", "history-detail-row");
            rowLink.append(
              createEl("span", "history-detail-label", "Link analisado"),
              createEl("span", "history-detail-link", linkOriginal)
            );
            detail.append(rowLink);
          }

          const rowResumo = createEl("div", "history-detail-row");
          rowResumo.append(
            createEl("span", "history-detail-label", "Resumo do diagnóstico"),
            createEl("p", "history-detail-text", resumo)
          );
          detail.append(rowResumo);

          trigger.addEventListener("click", () => {
            const isOpen = trigger.getAttribute("aria-expanded") === "true";
            trigger.setAttribute("aria-expanded", String(!isOpen));
            article.classList.toggle("is-open", !isOpen);
            detail.hidden = isOpen;
          });

          article.append(trigger, detail);
          return article;
        })
      );
    }

    async function loadUserHistory(userId) {
      historyCount.textContent = "Carregando histórico...";
      const res = await apiFetch(`/usuarios/${encodeURIComponent(userId)}/analises?limite=50`);
      if (res.status === 404) {
        clearStoredUser();
        renderProfile();
        renderHistory([]);
        return;
      }
      if (!res.ok || !Array.isArray(res.data)) {
        renderHistory([]);
        historyCount.textContent = "Não foi possível carregar o histórico agora";
        return;
      }
      renderHistory(res.data);
    }

    [nomeInput, emailInput].forEach((input) => {
      input.addEventListener("input", () => {
        profileError.hidden = true;
      });
    });

    profileForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      profileError.hidden = true;

      const nome = nomeInput.value.trim();
      const email = emailInput.value.trim().toLowerCase();

      if (nome.length < 2) {
        showProfileError("Informe seu nome", "Digite seu nome com pelo menos 2 caracteres para identificar o perfil.");
        nomeInput.focus();
        return;
      }

      if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        showProfileError("E-mail inválido", "Digite um endereço de e-mail válido, como nome@exemplo.com.");
        emailInput.focus();
        return;
      }

      if (profileSubmitBtn) profileSubmitBtn.disabled = true;

      const res = await apiFetch("/usuarios", {
        method: "POST",
        body: JSON.stringify({ nome, email })
      });

      if (profileSubmitBtn) profileSubmitBtn.disabled = false;

      if (res.ok && res.data) {
        setStoredUser({ id: res.data.id, nome: res.data.nome, email: res.data.email });
        profileForm.reset();
        renderProfile();
        await loadUserHistory(res.data.id);
        return;
      }

      if (res.status === 409) {
        showProfileError(
          "E-mail já cadastrado",
          `O endereço "${email}" já está cadastrado. Clique em "Já tenho conta (entrar com e-mail)" para acessar seu histórico.`
        );
        emailInput.focus();
        return;
      }

      showProfileError(
        "Não foi possível salvar",
        extractApiError(res.data, "Erro ao conectar com o servidor. Tente novamente em instantes.")
      );
    });

    if (loginEmailBtn) {
      loginEmailBtn.addEventListener("click", async () => {
        profileError.hidden = true;
        const email = emailInput.value.trim().toLowerCase();

        if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
          showProfileError("E-mail inválido", "Digite o e-mail já cadastrado para entrar na sua conta.");
          emailInput.focus();
          return;
        }

        loginEmailBtn.disabled = true;
        if (profileSubmitBtn) profileSubmitBtn.disabled = true;

        const res = await apiFetch("/usuarios/entrar", {
          method: "POST",
          body: JSON.stringify({ email })
        });

        loginEmailBtn.disabled = false;
        if (profileSubmitBtn) profileSubmitBtn.disabled = false;

        if (res.ok && res.data) {
          setStoredUser({ id: res.data.id, nome: res.data.nome, email: res.data.email });
          profileForm.reset();
          renderProfile();
          await loadUserHistory(res.data.id);
          return;
        }

        if (res.status === 404) {
          showProfileError(
            "Conta não encontrada",
            `Nenhuma conta encontrada para "${email}". Preencha seu nome e clique em "Criar perfil".`
          );
          nomeInput.focus();
          return;
        }

        showProfileError(
          "Não foi possível entrar",
          extractApiError(res.data, "Erro ao conectar com o servidor. Tente novamente em instantes.")
        );
      });
    }

    logoutBtn.addEventListener("click", () => {
      clearStoredUser();
      renderProfile();
      renderHistory([]);
    });

    renderProfile();
    const currentUser = getStoredUser();
    if (currentUser) {
      loadUserHistory(currentUser.id);
    } else {
      renderHistory([]);
    }
  }
});
