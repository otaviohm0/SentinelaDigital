# Roteiro de Apresentação (Até 3 Minutos) — Pitch Sentinela Digital

Roteiro enxuto para apresentar os **6 slides** ([docs/pitch.html](pitch.html) / [pitch.pdf](../pitch.pdf)) em **2 min 45 s a 3 min 00 s**, explicando as funcionalidades em linguagem simples do dia a dia e concentrando a parte técnica apenas no **Slide 5** (~25 s).

---

## 1. Cronograma & Divisão da Equipe (`~2 min 55 s`)

- **Dica de apresentação:** abra [docs/pitch.html](pitch.html) no navegador, clique em **Tela cheia** (ou `F11`) e avance com as setas `→` / `←`.
- **Regra de ouro:** nos Slides 1 a 4 e no 6, fale **somente do problema, da experiência de quem usa e do benefício** — deixe o nome das tecnologias apenas para o Slide 5.

| Integrante | Slides | Tempo alvo | Foco da fala |
|---|---|---|---|
| **Otávio Henrique** | Slides 1 e 2 | **~55 s** (`25s + 30s`) | Gancho inicial e dados reais do problema no Brasil |
| **Matheus Bezelga** | Slide 3 | **~35 s** | A solução explicada de forma humana e simples |
| **Wesli Souza** | Slide 4 | **~35 s** | O MVP na prática: o que o usuário envia, vê e usa no site |
| **Marcos Vinicius** | Slides 5 e 6 | **~50 s** (`25s + 25s`) | Stack tecnológica (único slide técnico), próximos passos e encerramento |

> Se apenas uma pessoa for apresentar tudo, siga exatamente a mesma ordem e tempo por slide sem precisar pausar para passar a palavra.

---

## 2. Roteiro Slide a Slide (`2 min 55 s`)

### Slide 1 — Capa & Gancho (`~25 s`) · *Otávio Henrique*
- **Aponte para:** o card à direita (SMS falso dos Correios barrado com nota `92 de 100`).
- **Fala:**
  > "Bom dia! Quem aqui já recebeu uma mensagem dizendo que a conta foi bloqueada, que o Pix deu erro ou que uma encomenda está parada na alfândega?  
  > *[pausa de 1–2 segundos]*  
  > Um golpe leva segundos para convencer alguém no susto. O **Sentinela Digital** nasceu para dar uma segunda opinião imediata antes do clique ou do Pix — gratuito, direto no navegador e sem exigir cadastro."

---

### Slide 2 — O Problema com Dados Reais (`~30 s`) · *Otávio Henrique*
- **Aponte para:** o painel escuro à direita (**40,85 mi**, **R$ 10,1 bi**, **+250 / hora**).
- **Fala:**
  > "E isso não é caso isolado. Segundo pesquisa oficial do **Instituto DataSenado**, **24% dos brasileiros** com 16 anos ou mais — **40,85 milhões de pessoas** — foram vítimas de golpes digitais em apenas um ano.  
  > Dados da **Febraban** mostram **R$ 10,1 bilhões** em prejuízos com fraudes eletrônicas em 2024, e o **Anuário do FBSP** registra mais de **250 ocorrências por hora**. Na hora da dúvida, falta uma ajuda rápida para saber se aquilo é armadilha."
- **Passagem:** *"E é exatamente assim que o Matheus vai mostrar a nossa solução."*

---

### Slide 3 — A Solução (`~35 s`) · *Matheus Bezelga*
- **Aponte para:** os 3 cards e a régua de cores no rodapé (`Baixo` a `Crítico`).
- **Fala:**
  > "O **Sentinela Digital** funciona em três passos simples:  
  > Primeiro, a pessoa envia do jeito que achar mais fácil — cola a mensagem, o link ou o **print da conversa** direto com `Ctrl+V`. Por privacidade, a foto é descartada na hora e nunca fica salva.  
  > Segundo, mostramos uma nota clara de **0 a 100** explicando cada sinal suspeito e dizendo o que fazer — inclusive orientando sobre o **MED** se ela já tiver feito um Pix.  
  > Terceiro, quem quiser acompanha alertas recentes, denuncia novos golpes para ajudar outras pessoas e vê seu histórico na conta."
- **Passagem:** *"Agora o Wesli mostra como isso funciona na prática."*

---

### Slide 4 — O MVP na Prática (`~35 s`) · *Wesli Souza*
- **Aponte para:** a janela da esquerda (`Você envia`), depois a da direita (`Você recebe`) e rapidamente os 4 blocos embaixo.
- **Fala:**
  > "Aqui vemos a tela real do MVP: na esquerda, o usuário coloca a mensagem, o link ou o print — neste caso, a falsa taxa dos Correios.  
  > Na hora, ele recebe o diagnóstico à direita: **Risco Crítico, 92 de 100**, com os motivos claros — pressa artificial, cobrança fora do canal oficial e site falso — e a recomendação do que fazer.  
  > Além disso, o site já entrega um **Inspetor Interativo** na página inicial, um **Mural de Alertas** dos últimos 7 dias, um **Canal de Denúncias** anônimo, **Guias Educativos** e a área **Minha Conta** com estatísticas e histórico."
- **Passagem:** *"O Marcos fecha mostrando a base tecnológica e os próximos passos."*

---

### Slide 5 — Arquitetura & Stack (`~25 s` — único slide técnico) · *Marcos Vinicius*
- **Aponte para:** as 4 caixas horizontais da esquerda para a direita.
- **Fala:**
  > "Para entregar tudo isso de forma leve e escalável, construímos o projeto em quatro camadas: interface pura em **HTML5, CSS3 e JavaScript**, backend assíncrono em **Python com FastAPI**, análise multimodal de texto, link e print com **Google Gemini**, e banco de dados relacional **MySQL** com Views, Procedure, Functions e auditoria.  
  > Tudo com privacidade — prints descartados em memória — e transparência total: se o motor ficar indisponível, o sistema avisa sem inventar nota."

---

### Slide 6 — Impacto & Encerramento (`~25 s`) · *Marcos Vinicius*
- **Aponte para:** os dois cards (`Entregue Hoje` e `Próximos Passos`) e a frase final.
- **Fala:**
  > "Hoje já entregamos um MVP completo funcionando ponta a ponta. Nos próximos passos, queremos criar um painel visual para curadoria rápida de denúncias, cruzar automaticamente golpes recém-reportados nas novas análises e levar educação digital para escolas e comunidades.  
  > Nosso objetivo é direto: **ajudar as pessoas a identificar golpes antes que eles aconteçam**. Muito obrigado!"

---

## 3. Demo ao Vivo Opcional (`+45 s`, se a banca pedir)

1. Abra `analisar.html`, clique em **"SMS dos Correios"** (ou cole um print com `Ctrl+V`) e clique em **"Analisar agora"** → mostre a nota e a recomendação.
2. Abra `conta.html` → mostre os 4 cartões de estatísticas (**Total de análises**, **Perfil de exposição**, **Golpes detectados**, **Maior risco**) e o histórico logo abaixo.

---

## 4. Respostas Rápidas para a Banca (Q&A)

| Pergunta | Resposta curta |
|---|---|
| **Fonte dos dados do Slide 2?** | **Instituto DataSenado** (out/2024: 24% da população 16+ / 40,85 mi de vítimas em 12 meses), **Febraban** (R$ 10,1 bi em 2024) e **Anuário FBSP** (+250 ocorrências/hora; 2,26 mi de registros; +430% desde 2018). |
| **Os prints ficam salvos?** | **Não.** A imagem é redimensionada no navegador, analisada na hora e descartada imediatamente; apenas o resumo em texto vai para o banco. |
| **Qual o diferencial frente a um chat comum?** | Zero atrito em uma tela só, nota padronizada `0–100`, proteção contra manipulação no texto/print, orientação prática com MED, histórico pessoal com perfil de exposição e mural comunitário de alertas. |
| **Como funciona o banco local vs. nuvem?** | Localmente usa `MySQL 8+` com Views, Stored Procedure, Functions e Triggers em `audit_logs`; na nuvem (`Vercel + TiDB Cloud`), faz fallback automático ORM sem quebrar nenhuma rota. |
