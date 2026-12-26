// Telas "Lista de processos" e "Detalhe do processo".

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

// Tela "Lista de processos"
const telaLista = document.getElementById("tela-lista");
const formulario = document.getElementById("formulario");
const tituloFormulario = document.getElementById("titulo-formulario");
const campoDataAbertura = document.getElementById("data_abertura");
const botaoCancelar = document.getElementById("cancelar");
const campoBusca = document.getElementById("busca");
const avisoLista = document.getElementById("aviso-lista");
const tabela = document.getElementById("tabela");

// Tela "Detalhe do processo"
const telaDetalhe = document.getElementById("tela-detalhe");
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

let telaAtual = telaLista;
let visita = 0; // aumenta a cada troca de tela ou de processo
let idDoDetalhe = null; // id que está no endereço. null: a tela é a Lista
let processoAtual = null; // processo do detalhe. null: ainda não carregou
let idEmEdicao = null; // null: o formulário está cadastrando
let idPrazoEmEdicao = null; // o mesmo, no formulário de prazos
let ultimaConsulta = 0; // número da consulta mais recente, nas duas telas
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

// --- Mensagens ---

// Cada tela tem a sua mensagem. Aqui, vale a da tela aberta.
function mostrarMensagem(texto, ehErro = false) {
  const mensagem = telaAtual.querySelector(".mensagem");
  mensagem.textContent = texto;
  mensagem.classList.toggle("erro", ehErro);
  if (!texto) return;

  // A mensagem fica abaixo do formulário e pode estar fora da janela.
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
    await carregarTela(); // outra aba pode ter mudado os dados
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
async function executar(acao) {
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
    await carregarTela();
    return;
  }

  // O botão clicado pode ter saído da tela. Sem isso, quem usa só o teclado
  // voltaria para o começo da página. offsetParent é null no elemento escondido e
  // no body, que recebe o foco quando o elemento some.
  const perdeuFoco = idAnterior && document.activeElement.offsetParent === null;
  if (idFoco || perdeuFoco) {
    const opcoes = [
      document.getElementById(idFoco ?? idAnterior),
      telaAtual === telaLista ? campoBusca : campoFiltro,
      telaAtual.querySelector("h2"),
    ];
    // O primeiro que existe e está visível.
    opcoes.find((elemento) => elemento && elemento.offsetParent !== null).focus();
  }
}

// --- Partes usadas nas duas telas ---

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
  botao.addEventListener("click", aoClicar);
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
  await carregarTela();
  return resultado;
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
  ultimaConsulta += 1;
  const estaConsulta = ultimaConsulta;
  const trecho = campoBusca.value.trim();
  const parametros = new URLSearchParams({ numero_parcial: trecho });

  const resultado = await chamarApi("GET", `/processos?${parametros}`);

  // As respostas podem chegar fora de ordem. Só a consulta mais recente vale.
  if (estaConsulta !== ultimaConsulta) return;

  const textoVazio = trecho
    ? `Nenhum processo encontrado para a busca "${trecho}".`
    : "Nenhum processo cadastrado.";
  preencherTabela(tabela, avisoLista, resultado, criarLinha, textoVazio);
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
  campoBusca.value = ""; // a busca poderia esconder o processo salvo
  mostrarMensagem(`Processo ${numero} salvo.`);
  await carregarLista();
  return `editar-${id}`; // leva até a linha do processo salvo
}

// --- Encerrar, reabrir e excluir processo ---

// As duas telas usam encerrar e reabrir.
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

// Identifica o prazo nas mensagens e nos botões. A data separa dois prazos com a
// mesma descrição, que não tem tamanho máximo e por isso é cortada.
function nomearPrazo({ descricao, data_limite }) {
  const curta = descricao.length > 80 ? `${descricao.slice(0, 80)}...` : descricao;
  return `"${curta}" (${formatarData(data_limite)})`;
}

function criarLinhaPrazo(prazo) {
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
  acoes.append(...criarBotoesDoPrazo(prazo));
  if (!acoes.hasChildNodes()) acoes.textContent = "Nenhuma";
  return linha;
}

// Em processo encerrado, a única ação permitida é marcar (RN-06).
function criarBotoesDoPrazo(prazo) {
  const { id } = prazo;
  const nome = `prazo ${nomearPrazo(prazo)}`;
  const ativo = processoAtual.status === "ativo";
  const botoes = [];

  if (!prazo.cumprido) {
    const texto = "Marcar como cumprido";
    botoes.push(
      criarBotao(`cumprido-${id}`, texto, `${texto} o ${nome}`, () => marcar(prazo)),
    );
  } else if (ativo) {
    const texto = "Desmarcar cumprido";
    botoes.push(
      criarBotao(`cumprido-${id}`, texto, `${texto} do ${nome}`, () => desmarcar(prazo)),
    );
  }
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
  ultimaConsulta += 1;
  const estaConsulta = ultimaConsulta;
  const situacao = campoFiltro.value;
  const parametros = new URLSearchParams({ situacao });
  const caminho = `/processos/${idDoDetalhe}`;

  // As duas consultas saem juntas.
  const [processo, prazos] = await Promise.all([
    chamarApi("GET", caminho),
    chamarApi("GET", `${caminho}/prazos?${parametros}`),
  ]);

  // Vale só a consulta mais recente, como na Lista.
  if (estaConsulta !== ultimaConsulta) return;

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

// --- Marcar, desmarcar e excluir prazo ---

function marcar(prazo) {
  executar(async () => {
    await mudar(
      "POST",
      `/prazos/${prazo.id}/cumprido`,
      `Prazo ${nomearPrazo(prazo)} marcado como cumprido.`,
      { cumprido: true },
    );
  });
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
  });
}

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

// "#/processos/1" devolve "1". Qualquer outro endereço devolve null e abre a Lista.
function lerIdDoEndereco() {
  const partes = location.hash.match(/^#\/processos\/([^/]+)$/);
  if (!partes) return null;
  // O que não é número vira 0, que a API recusa com a mensagem certa.
  return /^\d+$/.test(partes[1]) ? partes[1] : "0";
}

function carregarTela() {
  return telaAtual === telaLista ? carregarLista() : carregarDetalhe();
}

// Mostra a tela do endereço, sem nada que sobrou da visita anterior. A busca da
// Lista continua, para a pessoa voltar ao mesmo resultado.
function abrirTela() {
  visita += 1;
  idDoDetalhe = lerIdDoEndereco();
  processoAtual = null;
  telaAtual = idDoDetalhe === null ? telaLista : telaDetalhe;
  telaLista.hidden = telaAtual !== telaLista;
  telaDetalhe.hidden = telaAtual !== telaDetalhe;

  mostrarMensagem("");
  iniciarCadastro();
  iniciarCadastroPrazo();
  campoFiltro.value = "";
  tabela.hidden = true;
  avisoLista.textContent = "Carregando...";
  conteudoDetalhe.hidden = true;
  avisoDetalhe.textContent = "Carregando...";

  const titulo = telaAtual.querySelector("h2");
  document.title = `${titulo.textContent} - Controle de prazos`;
  carregarTela();
}

// --- Início ---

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
  telaAtual.querySelector("h2").focus();
});

// Refaz o limite ao entrar no campo, porque a página pode ficar aberta de um dia
// para o outro.
campoDataAbertura.addEventListener("focus", limitarDataAbertura);

limitarDataAbertura();
abrirTela();
