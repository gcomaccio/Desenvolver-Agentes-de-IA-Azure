// Tela "Lista de processos".

const SEM_CONEXAO =
  "Não foi possível falar com o servidor. Verifique se ele está ligado e tente de novo.";
const ERRO_INESPERADO =
  "Ocorreu um erro no servidor. Confira a lista antes de tentar de novo.";

const mensagem = document.getElementById("mensagem");
const formulario = document.getElementById("formulario");
const tituloFormulario = document.getElementById("titulo-formulario");
const campoDataAbertura = document.getElementById("data_abertura");
const botaoCancelar = document.getElementById("cancelar");
const campoBusca = document.getElementById("busca");
const avisoLista = document.getElementById("aviso-lista");
const tabela = document.getElementById("tabela");
const linhas = document.getElementById("linhas");

let idEmEdicao = null; // null: o formulário está cadastrando
let ultimaConsulta = 0; // número da consulta mais recente da lista
let ocupado = false; // true enquanto uma ação espera a resposta da API

// --- Comunicação com a API ---

// Devolve sempre { ok, dados, erro, campos }, mesmo quando algo falha.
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
      dados,
      erro: dados.detail ?? ERRO_INESPERADO,
      campos: dados.campos ?? {},
    };
  } catch {
    // O erro 500 pode vir como texto comum, que não é JSON.
    return { ok: false, erro: ERRO_INESPERADO, campos: {} };
  }
}

// --- Mensagens ---

function mostrarMensagem(texto, ehErro = false) {
  mensagem.textContent = texto;
  mensagem.classList.toggle("erro", ehErro);
}

function limparErrosDosCampos() {
  for (const erro of formulario.querySelectorAll(".erro-campo")) {
    erro.textContent = "";
  }
  for (const campo of formulario.querySelectorAll("[aria-invalid]")) {
    campo.removeAttribute("aria-invalid");
  }
}

function mostrarErrosDosCampos(campos) {
  for (const [nome, texto] of Object.entries(campos)) {
    document.getElementById(`erro-${nome}`).textContent = texto;
    document.getElementById(nome).setAttribute("aria-invalid", "true");
  }
  formulario.querySelector("[aria-invalid]").focus();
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
  const idAnterior = document.activeElement.id;
  let idFoco;

  mostrarMensagem("");
  travarBotoes(true);
  try {
    idFoco = await acao();
  } finally {
    travarBotoes(false);
  }

  // O botão clicado pode ter saído da tela. Sem isso, quem usa só o teclado
  // voltaria para o começo da página.
  const perdeuFoco = idAnterior && document.activeElement === document.body;
  if (idFoco || perdeuFoco) {
    (document.getElementById(idFoco ?? idAnterior) ?? campoBusca).focus();
  }
}

// --- Lista ---

// "2026-01-31" vira "31/01/2026". Não usa new Date(), que leria a data no
// horário UTC e poderia mostrar o dia anterior.
function formatarData(data) {
  return data.split("-").reverse().join("/");
}

function criarBotao(id, texto, processo, aoClicar) {
  const botao = document.createElement("button");
  botao.type = "button";
  botao.id = id;
  botao.textContent = texto;
  // Nome lido pelo leitor de tela: diz de qual processo é o botão.
  botao.setAttribute("aria-label", `${texto} processo ${processo.numero}`);
  botao.disabled = ocupado;
  botao.addEventListener("click", aoClicar);
  return botao;
}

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
  acoes.append(
    criarBotao(`editar-${id}`, "Editar", processo, () => iniciarEdicao(processo)),
    processo.status === "ativo"
      ? criarBotao(`status-${id}`, "Encerrar", processo, () => encerrar(processo))
      : criarBotao(`status-${id}`, "Reabrir", processo, () => reabrir(processo)),
    criarBotao(`excluir-${id}`, "Excluir", processo, () => excluir(processo)),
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

  const processos = resultado.ok ? resultado.dados : [];
  linhas.replaceChildren(...processos.map(criarLinha));
  tabela.hidden = processos.length === 0;

  if (!resultado.ok) {
    avisoLista.textContent = `A lista não foi carregada. ${resultado.erro}`;
  } else if (processos.length > 0) {
    avisoLista.textContent = "";
  } else if (trecho) {
    avisoLista.textContent = `Nenhum processo encontrado para a busca "${trecho}".`;
  } else {
    avisoLista.textContent = "Nenhum processo cadastrado.";
  }
}

// --- Cadastrar e editar ---

// Impede escolher uma data futura no calendário. Quem digita a data ainda pode
// enviá-la: quem recusa é a API. Usa a data local, porque toISOString() usa o
// horário UTC e, à noite, já daria o dia seguinte.
function limitarDataAbertura() {
  const hoje = new Date();
  const mes = String(hoje.getMonth() + 1).padStart(2, "0");
  const dia = String(hoje.getDate()).padStart(2, "0");
  const limite = `${hoje.getFullYear()}-${mes}-${dia}`;
  // Só muda quando o dia muda: mexer no max apaga uma data digitada pela metade.
  if (campoDataAbertura.max !== limite) campoDataAbertura.max = limite;
}

function iniciarCadastro() {
  idEmEdicao = null;
  formulario.reset();
  limparErrosDosCampos();
  tituloFormulario.textContent = "Cadastrar processo";
  botaoCancelar.hidden = true;
}

function iniciarEdicao(processo) {
  mostrarMensagem("");
  limparErrosDosCampos();
  idEmEdicao = processo.id;
  for (const nome of ["numero", "tipo", "data_abertura", "procurador_responsavel"]) {
    document.getElementById(nome).value = processo[nome];
  }
  tituloFormulario.textContent = `Editar processo ${processo.numero}`;
  botaoCancelar.hidden = false;
  document.getElementById("numero").focus();
}

async function salvar() {
  limparErrosDosCampos();
  const dados = Object.fromEntries(new FormData(formulario));
  const resultado =
    idEmEdicao === null
      ? await chamarApi("POST", "/processos", dados)
      : await chamarApi("PUT", `/processos/${idEmEdicao}`, dados);

  if (!resultado.ok) {
    // O formulário continua preenchido, para a pessoa corrigir.
    if (Object.keys(resultado.campos).length > 0) {
      mostrarErrosDosCampos(resultado.campos);
    } else {
      mostrarMensagem(resultado.erro, true);
      // A mensagem fica abaixo do formulário e pode estar fora da janela.
      mensagem.scrollIntoView({ block: "nearest" });
      await carregarLista(); // o processo pode ter sido excluído em outra aba
    }
    return;
  }

  const { id, numero } = resultado.dados;
  iniciarCadastro();
  campoBusca.value = ""; // a busca poderia esconder o processo salvo
  mostrarMensagem(`Processo ${numero} salvo.`);
  await carregarLista();
  return `editar-${id}`; // leva até a linha do processo salvo
}

// --- Encerrar, reabrir e excluir ---

async function mudarProcesso(metodo, caminho, textoSucesso) {
  const resultado = await chamarApi(metodo, caminho);
  mostrarMensagem(resultado.ok ? textoSucesso : resultado.erro, !resultado.ok);
  // Atualiza também no erro: outra aba pode ter mudado o processo.
  await carregarLista();
  return resultado.ok;
}

function encerrar({ id, numero }) {
  executar(async () => {
    await mudarProcesso(
      "POST",
      `/processos/${id}/encerrar`,
      `Processo ${numero} encerrado.`,
    );
  });
}

function reabrir({ id, numero }) {
  executar(async () => {
    if (!confirm(`Reabrir o processo ${numero}? O status voltará a ser ativo.`)) return;
    await mudarProcesso(
      "POST",
      `/processos/${id}/reabrir`,
      `Processo ${numero} reaberto.`,
    );
  });
}

function excluir({ id, numero }) {
  executar(async () => {
    if (!confirm(`Excluir o processo ${numero}? Esta ação não pode ser desfeita.`)) return;
    const excluiu = await mudarProcesso(
      "DELETE",
      `/processos/${id}`,
      `Processo ${numero} excluído.`,
    );
    if (excluiu && idEmEdicao === id) iniciarCadastro();
  });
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

// Refaz o limite ao entrar no campo, porque a página pode ficar aberta de um dia
// para o outro.
campoDataAbertura.addEventListener("focus", limitarDataAbertura);

limitarDataAbertura();
carregarLista();
