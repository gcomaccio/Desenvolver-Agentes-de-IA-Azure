// Telas "Painel de prazos", "Lista de processos" e "Detalhe do processo".

const SEM_CONEXAO =
  "Não foi possível falar com o servidor. Verifique se ele está ligado e tente de novo.";
const ERRO_INESPERADO =
  "Ocorreu um erro no servidor. Confira a lista antes de tentar de novo.";

// Texto de cada situação. A chave é o valor que vem da API.
const SITUACOES = {
  vencido: "Vencido",
  perto_de_vencer: "Perto de vencer",
  pendente: "Pendente",
  cumprido: "Cumprido",
};

// Tela "Painel de prazos"
const campoFiltroPainel = document.getElementById("filtro-painel");
const campoProcuradorPainel = document.getElementById("busca-procurador-painel");
const avisoPainel = document.getElementById("aviso-painel");
const tabelaPainel = document.getElementById("tabela-painel");

// Tela "Lista de processos"
const formulario = document.getElementById("formulario");
const tituloFormulario = document.getElementById("titulo-formulario");
const campoDataAbertura = document.getElementById("data_abertura");
const botaoCancelar = document.getElementById("cancelar");
const campoBusca = document.getElementById("busca");
const campoBuscaProcurador = document.getElementById("busca-procurador");
const avisoLista = document.getElementById("aviso-lista");
const tabela = document.getElementById("tabela");

// Tela "Detalhe do processo"
const avisoDetalhe = document.getElementById("aviso-detalhe");
const conteudoDetalhe = document.getElementById("conteudo-detalhe");
const avisoEncerrado = document.getElementById("aviso-encerrado");
const botaoStatus = document.getElementById("mudar-status");
const formularioPrazo = document.getElementById("formulario-prazo");
const tituloFormularioPrazo = document.getElementById("titulo-formulario-prazo");
const botaoCancelarPrazo = document.getElementById("cancelar-prazo");
const campoFiltro = document.getElementById("filtro-situacao");
const avisoPrazos = document.getElementById("aviso-prazos");
const tabelaPrazos = document.getElementById("tabela-prazos");

// O que muda de uma tela para outra:
// - secao: a parte da página que aparece;
// - menu e marca: o link destacado e o valor do aria-current dele. O Detalhe não tem
//   link próprio: "true" diz que ele faz parte de Processos;
// - filtro: recebe o foco ao marcar ou desmarcar um prazo e quando o botão clicado some;
// - conteudo e aviso: o que fica escondido, e o texto no lugar, até a API responder;
// - carregar: a função que busca os dados.
const telas = {
  painel: {
    secao: document.getElementById("tela-painel"),
    menu: document.getElementById("menu-painel"),
    marca: "page",
    filtro: campoFiltroPainel,
    conteudo: tabelaPainel,
    aviso: avisoPainel,
    carregar: carregarPainel,
  },
  lista: {
    secao: document.getElementById("tela-lista"),
    menu: document.getElementById("menu-processos"),
    marca: "page",
    filtro: campoBusca,
    conteudo: tabela,
    aviso: avisoLista,
    carregar: carregarLista,
  },
  detalhe: {
    secao: document.getElementById("tela-detalhe"),
    menu: document.getElementById("menu-processos"),
    marca: "true",
    filtro: campoFiltro,
    conteudo: conteudoDetalhe,
    aviso: avisoDetalhe,
    carregar: carregarDetalhe,
  },
};

let telaAtual = telas.painel;
let visita = 0; // aumenta a cada troca de tela ou de processo
let idDoDetalhe = null; // id que está no endereço. null: a tela não é o Detalhe
let processoAtual = null; // processo do detalhe. null: ainda não carregou
let idEmEdicao = null; // null: o formulário está cadastrando
let idPrazoEmEdicao = null; // o mesmo, no formulário de prazos
let ultimaConsulta = 0; // número da consulta mais recente, em qualquer tela
let ocupado = false; // true enquanto uma ação espera a resposta da API

// --- Comunicação com a API ---

// Devolve sempre { ok, codigo, dados, erro, campos }, mesmo quando algo falha.
async function chamarApi(metodo, caminho, corpo) {
  const opcoes = { method: metodo };
  if (corpo) {
    opcoes.headers = { "Content-Type": "application/json" };
    opcoes.body = JSON.stringify(corpo);
  }

  let resposta;
  try {
    resposta = await fetch(caminho, opcoes);
  } catch {
    return { ok: false, erro: SEM_CONEXAO, campos: {} };
  }

  if (resposta.status === 204) {
    return { ok: true }; // deu certo e não há corpo para ler
  }

  try {
    const dados = await resposta.json();
    return {
      ok: resposta.ok,
      codigo: resposta.status,
      dados,
      erro: dados.detail ?? ERRO_INESPERADO,
      campos: dados.campos ?? {},
    };
  } catch {
    // O erro 500 pode vir como texto comum, que não é JSON.
    return { ok: false, erro: ERRO_INESPERADO, campos: {} };
  }
}

// Para as ações que mudam dados. Devolve null se a pessoa trocou de tela durante a
// espera: o resultado já não pertence à tela que está aberta.
async function enviar(metodo, caminho, corpo) {
  const estaVisita = visita;
  const resultado = await chamarApi(metodo, caminho, corpo);
  return estaVisita === visita ? resultado : null;
}

// Para buscar os dados de uma tela, com um ou mais caminhos ao mesmo tempo. As
// respostas podem chegar fora de ordem: devolve null se já saiu uma consulta mais nova.
async function consultar(...caminhos) {
  ultimaConsulta += 1;
  const estaConsulta = ultimaConsulta;
  const resultados = await Promise.all(
    caminhos.map((caminho) => chamarApi("GET", caminho)),
  );
  return estaConsulta === ultimaConsulta ? resultados : null;
}

// --- Mensagens ---

// Cada tela tem a sua mensagem. Aqui, vale a da tela aberta.
function mostrarMensagem(texto, ehErro = false) {
  const mensagem = telaAtual.secao.querySelector(".mensagem");
  mensagem.textContent = texto;
  mensagem.classList.toggle("erro", ehErro);
  if (!texto) return;

  // A mensagem fica ao lado ou acima do filtro e pode estar fora da janela.
  const { top, bottom } = mensagem.getBoundingClientRect();
  if (top < 0 || bottom > window.innerHeight) {
    mensagem.scrollIntoView({ block: "nearest" });
  }
}

function limparErrosDosCampos(formulario) {
  for (const erro of formulario.querySelectorAll(".erro-campo")) {
    erro.textContent = "";
  }
  for (const campo of formulario.querySelectorAll("[aria-invalid]")) {
    campo.removeAttribute("aria-invalid");
  }
}

function mostrarErrosDosCampos(formulario, campos) {
  for (const [nome, texto] of Object.entries(campos)) {
    formulario.querySelector(`#erro-${nome}`).textContent = texto;
    formulario.elements[nome].setAttribute("aria-invalid", "true");
  }
  formulario.querySelector("[aria-invalid]").focus();
}

// O formulário continua preenchido, para a pessoa corrigir.
async function mostrarErroAoSalvar(formulario, resultado) {
  if (Object.keys(resultado.campos).length > 0) {
    mostrarErrosDosCampos(formulario, resultado.campos);
  } else {
    mostrarMensagem(resultado.erro, true);
    await telaAtual.carregar(); // outra aba pode ter mudado os dados
  }
}

// --- Uma ação por vez ---

function travarBotoes(travar) {
  ocupado = travar;
  for (const botao of document.querySelectorAll("button")) {
    botao.disabled = travar;
  }
}

// Trava os botões durante a ação, para ela não ser enviada duas vezes.
// A ação pode devolver o id do elemento que deve receber o foco no final.
// Com rolar = false, a página não rola até esse elemento.
async function executar(acao, rolar = true) {
  if (ocupado) return;
  const estaVisita = visita;
  const idAnterior = document.activeElement.id;
  let idFoco;

  mostrarMensagem("");
  travarBotoes(true);
  try {
    idFoco = await acao();
  } finally {
    travarBotoes(false);
  }

  if (estaVisita !== visita) {
    // A pessoa trocou de tela, e a nova pode ter carregado antes de a ação terminar.
    await telaAtual.carregar();
    return;
  }

  // O botão clicado pode ter saído da tela. Sem isso, quem usa só o teclado
  // voltaria para o começo da página. offsetParent é null no elemento escondido e
  // no body, que recebe o foco quando o elemento some.
  const perdeuFoco = idAnterior && document.activeElement.offsetParent === null;
  if (idFoco || perdeuFoco) {
    const opcoes = [
      document.getElementById(idFoco ?? idAnterior),
      telaAtual.filtro,
      telaAtual.secao.querySelector("h2"),
    ];
    // O primeiro que existe e está visível.
    const alvo = opcoes.find((elemento) => elemento && elemento.offsetParent !== null);
    alvo.focus({ preventScroll: !rolar });
  }
}

// --- Partes usadas em todas as telas ---

// "2026-01-31" vira "31/01/2026". Não usa new Date(), que leria a data no
// horário UTC e poderia mostrar o dia anterior.
function formatarData(data) {
  return data.split("-").reverse().join("/");
}

// Dia de hoje no computador, como "2026-01-31". Não usa toISOString(), que usa o
// horário UTC e, à noite, já daria o dia seguinte.
function dataDeHoje() {
  const hoje = new Date();
  const mes = String(hoje.getMonth() + 1).padStart(2, "0");
  const dia = String(hoje.getDate()).padStart(2, "0");
  return `${hoje.getFullYear()}-${mes}-${dia}`;
}

// "rotulo" é o nome lido pelo leitor de tela: diz de qual item é o botão.
function criarBotao(id, texto, rotulo, aoClicar) {
  const botao = document.createElement("button");
  botao.type = "button";
  botao.id = id;
  botao.textContent = texto;
  botao.setAttribute("aria-label", rotulo);
  botao.disabled = ocupado;
  // Ignora o segundo clique de um clique duplo (detail 2): a lista já pode ter mudado,
  // e ele cairia no botão de outra linha. No teclado, detail é 0.
  botao.addEventListener("click", (evento) => {
    if (evento.detail < 2) aoClicar();
  });
  // O foco muda ao apertar o mouse, antes do click. Sem isso, iria para a outra linha.
  botao.addEventListener("mousedown", (evento) => {
    if (evento.detail > 1) evento.preventDefault();
  });
  return botao;
}

// Mostra os itens na tabela ou, se não houver nenhum, o motivo.
function preencherTabela(tabela, aviso, resultado, criarLinha, textoVazio) {
  const itens = resultado.ok ? resultado.dados : [];
  tabela.tBodies[0].replaceChildren(...itens.map(criarLinha));
  tabela.hidden = itens.length === 0;

  if (!resultado.ok) {
    aviso.textContent = `A lista não foi carregada. ${resultado.erro}`;
  } else {
    aviso.textContent = itens.length > 0 ? "" : textoVazio;
  }
}

// Envia a ação, mostra o resultado e atualiza a tela.
async function mudar(metodo, caminho, textoSucesso, corpo) {
  const resultado = await enviar(metodo, caminho, corpo);
  if (!resultado) return null;
  mostrarMensagem(resultado.ok ? textoSucesso : resultado.erro, !resultado.ok);
  // Atualiza também no erro: outra aba pode ter mudado os dados.
  await telaAtual.carregar();
  return resultado;
}

// --- Prazos: partes usadas no Painel e no Detalhe ---

// Identifica o prazo nas mensagens e nos botões. A data separa dois prazos com a
// mesma descrição, que não tem tamanho máximo e por isso é cortada. No Painel, que
// mistura os processos, diz também de qual processo é o prazo.
function nomearPrazo({ descricao, data_limite, numero_processo }) {
  const curta = descricao.length > 80 ? `${descricao.slice(0, 80)}...` : descricao;
  const nome = `"${curta}" (${formatarData(data_limite)})`;
  return telaAtual === telas.painel ? `${nome} do processo ${numero_processo}` : nome;
}

// Linha com descrição, data limite, situação e os botões recebidos.
function montarLinhaDePrazo(prazo, botoes) {
  const linha = document.createElement("tr");

  const descricao = document.createElement("th");
  descricao.scope = "row";
  descricao.className = "descricao";
  descricao.textContent = prazo.descricao;
  linha.append(descricao);

  linha.insertCell().textContent = formatarData(prazo.data_limite);

  const situacao = document.createElement("span");
  situacao.className = `situacao ${prazo.situacao}`;
  situacao.textContent = SITUACOES[prazo.situacao];
  linha.insertCell().append(situacao);

  const acoes = linha.insertCell();
  acoes.className = "acoes";
  if (botoes.length > 0) acoes.append(...botoes);
  else acoes.textContent = "Nenhuma";
  return linha;
}

function criarBotaoCumprido(prazo) {
  const id = `cumprido-${prazo.id}`;
  const nome = `prazo ${nomearPrazo(prazo)}`;
  if (prazo.cumprido) {
    const texto = "Desmarcar cumprido";
    return criarBotao(id, texto, `${texto} do ${nome}`, () => desmarcar(prazo));
  }
  const texto = "Marcar como cumprido";
  return criarBotao(id, texto, `${texto} o ${nome}`, () => marcar(prazo));
}

// Marcar ou desmarcar pode mudar a linha de lugar (RN-10). Por isso, o foco vai para o
// filtro por situação, e não para o botão, e a página não rola.
function marcar(prazo) {
  executar(async () => {
    await mudar(
      "POST",
      `/prazos/${prazo.id}/cumprido`,
      `Prazo ${nomearPrazo(prazo)} marcado como cumprido.`,
      { cumprido: true },
    );
    return telaAtual.filtro.id;
  }, false);
}

function desmarcar(prazo) {
  executar(async () => {
    const nome = nomearPrazo(prazo);
    if (!confirm(`Desmarcar "cumprido" do prazo ${nome}? A situação voltará a depender da data limite.`)) return;
    await mudar(
      "POST",
      `/prazos/${prazo.id}/cumprido`,
      `Prazo ${nome} desmarcado.`,
      { cumprido: false },
    );
    return telaAtual.filtro.id;
  }, false);
}

// --- Painel ---

// A API não diz aqui se o processo está encerrado. Por isso, o botão de desmarcar
// sempre aparece e, se a API recusar (RN-06), a mensagem mostra o motivo.
function criarLinhaPainel(prazo) {
  const linha = montarLinhaDePrazo(prazo, [criarBotaoCumprido(prazo)]);
  const link = document.createElement("a");
  link.href = `#/processos/${prazo.processo_id}`;
  link.className = "numero-processo";
  link.textContent = prazo.numero_processo;
  linha.insertCell(0).append(link); // 0: primeira coluna

  const procurador = linha.insertCell(1); // 1: segunda coluna
  procurador.className = "procurador";
  procurador.textContent = prazo.procurador_responsavel;
  return linha;
}

async function carregarPainel() {
  const situacao = campoFiltroPainel.value;
  const procurador = campoProcuradorPainel.value.trim();
  const parametros = new URLSearchParams({ situacao, procurador_parcial: procurador });
  const resultados = await consultar(`/prazos?${parametros}`);
  if (!resultados) return;

  const textoVazio = situacao || procurador
    ? "Nenhum prazo encontrado com os filtros usados."
    : "Nenhum prazo cadastrado.";
  preencherTabela(tabelaPainel, avisoPainel, resultados[0], criarLinhaPainel, textoVazio);
}

// --- Lista ---

function criarLinha(processo) {
  const linha = document.createElement("tr");

  const numero = document.createElement("th");
  numero.scope = "row";
  numero.textContent = processo.numero;
  linha.append(numero);

  const tipo = linha.insertCell();
  tipo.textContent = processo.tipo;
  tipo.className = "inicial-maiuscula";

  linha.insertCell().textContent = formatarData(processo.data_abertura);
  linha.insertCell().textContent = processo.procurador_responsavel;

  const status = linha.insertCell();
  status.textContent = processo.status;
  status.className = "inicial-maiuscula";

  const acoes = linha.insertCell();
  acoes.className = "acoes";
  const { id } = processo;
  const nome = `processo ${processo.numero}`;
  acoes.append(
    criarBotao(`prazos-${id}`, "Ver prazos", `Ver prazos do ${nome}`, () => {
      location.hash = `#/processos/${id}`; // quem troca a tela é o hashchange
    }),
    criarBotao(`editar-${id}`, "Editar", `Editar ${nome}`, () => iniciarEdicao(processo)),
    processo.status === "ativo"
      ? criarBotao(`status-${id}`, "Encerrar", `Encerrar ${nome}`, () => encerrar(processo))
      : criarBotao(`status-${id}`, "Reabrir", `Reabrir ${nome}`, () => reabrir(processo)),
    criarBotao(`excluir-${id}`, "Excluir", `Excluir ${nome}`, () => excluir(processo)),
  );
  return linha;
}

async function carregarLista() {
  const numero = campoBusca.value.trim();
  const procurador = campoBuscaProcurador.value.trim();
  const parametros = new URLSearchParams({
    numero_parcial: numero,
    procurador_parcial: procurador,
  });
  const resultados = await consultar(`/processos?${parametros}`);
  if (!resultados) return;

  const textoVazio = numero || procurador
    ? "Nenhum processo encontrado com os filtros usados."
    : "Nenhum processo cadastrado.";
  preencherTabela(tabela, avisoLista, resultados[0], criarLinha, textoVazio);
}

// --- Cadastrar e editar processo ---

// Impede escolher uma data futura no calendário. Quem digita a data ainda pode
// enviá-la: quem recusa é a API.
function limitarDataAbertura() {
  const limite = dataDeHoje();
  // Só muda quando o dia muda: mexer no max apaga uma data digitada pela metade.
  if (campoDataAbertura.max !== limite) campoDataAbertura.max = limite;
}

function iniciarCadastro() {
  idEmEdicao = null;
  formulario.reset();
  limparErrosDosCampos(formulario);
  tituloFormulario.textContent = "Cadastrar processo";
  botaoCancelar.hidden = true;
}

function iniciarEdicao(processo) {
  mostrarMensagem("");
  limparErrosDosCampos(formulario);
  idEmEdicao = processo.id;
  for (const nome of ["numero", "tipo", "data_abertura", "procurador_responsavel"]) {
    document.getElementById(nome).value = processo[nome];
  }
  tituloFormulario.textContent = `Editar processo ${processo.numero}`;
  botaoCancelar.hidden = false;
  document.getElementById("numero").focus();
}

async function salvar() {
  limparErrosDosCampos(formulario);
  const dados = Object.fromEntries(new FormData(formulario));
  const resultado =
    idEmEdicao === null
      ? await enviar("POST", "/processos", dados)
      : await enviar("PUT", `/processos/${idEmEdicao}`, dados);

  if (!resultado) return;
  if (!resultado.ok) {
    await mostrarErroAoSalvar(formulario, resultado);
    return;
  }

  const { id, numero } = resultado.dados;
  iniciarCadastro();
  // Os filtros poderiam esconder o processo salvo.
  campoBusca.value = "";
  campoBuscaProcurador.value = "";
  mostrarMensagem(`Processo ${numero} salvo.`);
  await carregarLista();
  return `editar-${id}`; // leva até a linha do processo salvo
}

// --- Encerrar, reabrir e excluir processo ---

// A Lista e o Detalhe usam encerrar e reabrir.
function encerrar({ id, numero }) {
  executar(async () => {
    await mudar(
      "POST",
      `/processos/${id}/encerrar`,
      `Processo ${numero} encerrado.`,
    );
  });
}

function reabrir({ id, numero }) {
  executar(async () => {
    if (!confirm(`Reabrir o processo ${numero}? O status voltará a ser ativo.`)) return;
    await mudar(
      "POST",
      `/processos/${id}/reabrir`,
      `Processo ${numero} reaberto.`,
    );
  });
}

function excluir({ id, numero }) {
  executar(async () => {
    if (!confirm(`Excluir o processo ${numero}? Esta ação não pode ser desfeita.`)) return;
    const resultado = await mudar(
      "DELETE",
      `/processos/${id}`,
      `Processo ${numero} excluído.`,
    );
    if (resultado?.ok && idEmEdicao === id) iniciarCadastro();
  });
}

// --- Detalhe do processo ---

function criarLinhaPrazo(prazo) {
  return montarLinhaDePrazo(prazo, criarBotoesDoPrazo(prazo));
}

// Em processo encerrado, a única ação permitida é marcar (RN-06).
function criarBotoesDoPrazo(prazo) {
  const { id } = prazo;
  const nome = `prazo ${nomearPrazo(prazo)}`;
  const ativo = processoAtual.status === "ativo";
  const botoes = [];

  if (ativo || !prazo.cumprido) botoes.push(criarBotaoCumprido(prazo));
  if (ativo) {
    botoes.push(
      criarBotao(`editar-prazo-${id}`, "Editar", `Editar ${nome}`, () =>
        iniciarEdicaoPrazo(prazo),
      ),
      criarBotao(`excluir-prazo-${id}`, "Excluir", `Excluir ${nome}`, () =>
        excluirPrazo(prazo),
      ),
    );
  }
  return botoes;
}

function mostrarProcesso(processo) {
  processoAtual = processo;
  const dados = { ...processo, data_abertura: formatarData(processo.data_abertura) };
  for (const nome of ["numero", "tipo", "data_abertura", "procurador_responsavel", "status"]) {
    document.getElementById(`dado-${nome}`).textContent = dados[nome];
  }

  const ativo = processo.status === "ativo";
  botaoStatus.textContent = ativo ? "Encerrar processo" : "Reabrir processo";
  avisoEncerrado.hidden = ativo;
  formularioPrazo.hidden = !ativo;
  if (!ativo) iniciarCadastroPrazo(); // fecha a edição que estava aberta

  document.title = `Detalhe do processo ${processo.numero} - Controle de prazos`;
  avisoDetalhe.textContent = "";
  conteudoDetalhe.hidden = false;
}

async function carregarDetalhe() {
  const situacao = campoFiltro.value;
  const parametros = new URLSearchParams({ situacao });
  const caminho = `/processos/${idDoDetalhe}`;

  const resultados = await consultar(caminho, `${caminho}/prazos?${parametros}`);
  if (!resultados) return;
  const [processo, prazos] = resultados;

  if (processo.ok) {
    mostrarProcesso(processo.dados);
  } else if (processoAtual === null || processo.codigo === 404) {
    conteudoDetalhe.hidden = true;
    avisoDetalhe.textContent = processo.erro;
    return;
  }
  // Se só a conexão falhou, os dados e o que foi digitado continuam na tela.

  const textoVazio = situacao
    ? `Nenhum prazo com a situação "${SITUACOES[situacao]}".`
    : "Nenhum prazo cadastrado.";
  const resultado = processo.ok ? prazos : processo;
  preencherTabela(tabelaPrazos, avisoPrazos, resultado, criarLinhaPrazo, textoVazio);
}

// --- Cadastrar e editar prazo ---

function iniciarCadastroPrazo() {
  idPrazoEmEdicao = null;
  formularioPrazo.reset();
  limparErrosDosCampos(formularioPrazo);
  tituloFormularioPrazo.textContent = "Cadastrar prazo";
  botaoCancelarPrazo.hidden = true;
}

function iniciarEdicaoPrazo(prazo) {
  mostrarMensagem("");
  limparErrosDosCampos(formularioPrazo);
  idPrazoEmEdicao = prazo.id;
  const { descricao, data_limite } = formularioPrazo.elements;
  descricao.value = prazo.descricao;
  data_limite.value = prazo.data_limite;
  tituloFormularioPrazo.textContent = `Editar prazo ${nomearPrazo(prazo)}`;
  botaoCancelarPrazo.hidden = false;
  descricao.focus();
}

async function salvarPrazo() {
  limparErrosDosCampos(formularioPrazo);
  const dados = Object.fromEntries(new FormData(formularioPrazo));

  // Datas como "2026-01-31" podem ser comparadas como texto. Com campo vazio, não
  // pergunta nada: a API vai recusar.
  const preenchido = dados.descricao.trim() && dados.data_limite;
  if (preenchido && dados.data_limite < dataDeHoje()) {
    const data = formatarData(dados.data_limite);
    if (!confirm(`A data limite ${data} já passou. Salvar mesmo assim?`)) {
      return "data_limite";
    }
  }

  const resultado =
    idPrazoEmEdicao === null
      ? await enviar("POST", `/processos/${processoAtual.id}/prazos`, dados)
      : await enviar("PUT", `/prazos/${idPrazoEmEdicao}`, dados);

  if (!resultado) return;
  if (!resultado.ok) {
    if (resultado.codigo === 404) iniciarCadastroPrazo(); // foi excluído em outra aba
    await mostrarErroAoSalvar(formularioPrazo, resultado);
    return;
  }

  iniciarCadastroPrazo();
  campoFiltro.value = ""; // o filtro poderia esconder o prazo salvo
  mostrarMensagem(`Prazo ${nomearPrazo(resultado.dados)} salvo.`);
  await carregarDetalhe();
  return `editar-prazo-${resultado.dados.id}`; // leva até a linha do prazo salvo
}

// --- Excluir prazo ---

function excluirPrazo(prazo) {
  executar(async () => {
    const nome = nomearPrazo(prazo);
    if (!confirm(`Excluir o prazo ${nome}? Esta ação não pode ser desfeita.`)) return;
    const resultado = await mudar("DELETE", `/prazos/${prazo.id}`, `Prazo ${nome} excluído.`);
    // 404: outra aba já tinha excluído.
    const saiu = resultado?.ok || resultado?.codigo === 404;
    if (saiu && idPrazoEmEdicao === prazo.id) iniciarCadastroPrazo();
  });
}

// --- Troca de tela ---

// "#/processos" é a Lista e "#/processos/1" é o Detalhe do processo 1. Qualquer outro
// endereço, inclusive vazio, abre o Painel.
function lerEndereco() {
  if (/^#\/processos\/?$/.test(location.hash)) return { tela: telas.lista, id: null };
  const partes = location.hash.match(/^#\/processos\/([^/]+)$/);
  if (!partes) return { tela: telas.painel, id: null };
  // O que não é número vira 0, que a API recusa com a mensagem certa.
  return { tela: telas.detalhe, id: /^\d+$/.test(partes[1]) ? partes[1] : "0" };
}

// Mostra a tela do endereço, sem nada que sobrou da visita anterior. Os dois filtros do
// Painel e os dois da Lista continuam, para a pessoa voltar ao mesmo resultado.
function abrirTela() {
  const { tela, id } = lerEndereco();
  visita += 1;
  telaAtual = tela;
  idDoDetalhe = id;
  processoAtual = null;

  for (const outra of Object.values(telas)) {
    outra.secao.hidden = outra !== tela;
    outra.conteudo.hidden = true;
    outra.aviso.textContent = "Carregando...";
    outra.menu.removeAttribute("aria-current");
  }
  tela.menu.setAttribute("aria-current", tela.marca);

  // Os botões do Painel e do Detalhe usam os mesmos ids. Esvaziar as tabelas garante
  // que só existam os da tela aberta.
  for (const corpo of document.querySelectorAll("tbody")) corpo.replaceChildren();

  mostrarMensagem("");
  iniciarCadastro();
  iniciarCadastroPrazo();
  campoFiltro.value = "";

  const titulo = tela.secao.querySelector("h2");
  document.title = `${titulo.textContent} - Controle de prazos`;
  tela.carregar();
}

// --- Início ---

campoFiltroPainel.addEventListener("change", carregarPainel);
campoProcuradorPainel.addEventListener("input", carregarPainel);

formulario.addEventListener("submit", (evento) => {
  evento.preventDefault(); // sem isso, o navegador recarregaria a página
  executar(salvar);
});

botaoCancelar.addEventListener("click", () => {
  mostrarMensagem("");
  iniciarCadastro();
  document.getElementById("numero").focus();
});

campoBusca.addEventListener("input", carregarLista);
campoBuscaProcurador.addEventListener("input", carregarLista);

formularioPrazo.addEventListener("submit", (evento) => {
  evento.preventDefault();
  executar(salvarPrazo);
});

botaoCancelarPrazo.addEventListener("click", () => {
  mostrarMensagem("");
  iniciarCadastroPrazo();
  document.getElementById("descricao").focus();
});

botaoStatus.addEventListener("click", () => {
  if (processoAtual.status === "ativo") encerrar(processoAtual);
  else reabrir(processoAtual);
});

campoFiltro.addEventListener("change", carregarDetalhe);

// Acontece quando o endereço muda depois do #, inclusive pelo botão Voltar.
window.addEventListener("hashchange", () => {
  abrirTela();
  window.scrollTo(0, 0);
  telaAtual.secao.querySelector("h2").focus();
});

// Refaz o limite ao entrar no campo, porque a página pode ficar aberta de um dia
// para o outro.
campoDataAbertura.addEventListener("focus", limitarDataAbertura);

limitarDataAbertura();
abrirTela();
