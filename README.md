# 🤖 Gerador Automático de GRU - PagTesouro

Este projeto consiste em uma aplicação de desktop com interface gráfica (GUI) desenvolvida em Python para automatizar o processo de geração de Guias de Recolhimento da União (GRU) em lote, utilizando o portal PagTesouro do Tesouro Nacional.

A ferramenta lê os dados de um arquivo de planilha (`.xlsx` ou `.csv`), navega pelo site, preenche os formulários para cada registro e baixa o boleto em PDF, renomeando-o de forma organizada.

## ✨ Funcionalidades

- **Interface Gráfica Simples**: Interface intuitiva construída com Tkinter para facilitar o uso.
- **Processamento em Lote**: Gera centenas de GRUs a partir de uma única planilha de dados.
- **Entrada Flexível**: Suporta arquivos de dados nos formatos `.xlsx`, `.xls` e `.csv`.
- **Validação de CPF**: Corrige automaticamente CPFs (removendo máscaras e adicionando zeros à esquerda) e valida o número antes de prosseguir.
- **Configuração Editável**: Permite ao usuário alterar os códigos de Órgão, Unidade Gestora e Serviço diretamente na interface, mantendo os valores padrão pré-preenchidos.
- **Download de Modelo**: Permite baixar um modelo de planilha `.xlsx` já formatado para garantir a compatibilidade dos dados.
- **Automação Robusta**: Utiliza Selenium para interagir com o site, com esperas inteligentes e simulação de comportamento humano para maior estabilidade.
- **Feedback em Tempo Real**: Exibe um log detalhado de todas as ações, sucessos e falhas, além de uma barra de progresso.
- **Organização dos Arquivos**: Salva os PDFs gerados em uma pasta escolhida pelo usuário, com nomes padronizados (`CPF_Nome_do_Contribuinte.pdf`).

## 🔧 Pré-requisitos

Antes de executar a aplicação, certifique-se de que você tem os seguintes itens instalados:

1.  **Python 3.8 ou superior**: [Download Python](https://www.python.org/downloads/)
2.  **Google Chrome**: A automação é feita através do Chrome. [Download Chrome](https://www.google.com/chrome/)

> **Nota sobre o ChromeDriver:**
> As versões recentes da biblioteca `selenium` geralmente gerenciam o download e a atualização do ChromeDriver automaticamente. Na maioria dos casos, você **não precisa** fazer nada.
> Se, por algum motivo (como restrições de rede), a automação falhar com um erro relacionado ao `chromedriver`, você pode baixá-lo manualmente no [site oficial](https://googlechromelabs.github.io/chrome-for-testing/) e colocar o executável na mesma pasta do arquivo `main.py`.

## ⚙️ Instalação

1.  **Clone o repositório:**
    ```bash
    git clone [https://github.com/seu-usuario/seu-repositorio.git](https://github.com/seu-usuario/seu-repositorio.git)
    cd seu-repositorio
    ```

2.  **Crie um ambiente virtual (recomendado):**
    ```bash
    python -m venv venv
    ```

3.  **Ative o ambiente virtual:**
    * **Windows:**
        ```bash
        .\venv\Scripts\activate
        ```
    * **Linux/macOS:**
        ```bash
        source venv/bin/activate
        ```

4.  **Instale as dependências:**
    ```bash
    pip install -r requirements.txt
    ```

## ▶️ Como Usar

1.  **Execute a aplicação:**
    ```bash
    python main.py
    ```

2.  **Prepare seu arquivo de dados:**
    * Clique em **"Download Modelo XLSX"** para baixar uma planilha pré-formatada.
    * Preencha a planilha com as colunas obrigatórias: `CPF`, `Nome` e `Valor`.
    * Salve o arquivo.

3.  **Configure a aplicação:**
    * **Passo 1**: Clique em **"Selecionar Arquivo..."** e escolha a sua planilha de dados.
    * **Passo 2**: Clique em **"Selecionar Pasta..."** e escolha o diretório onde os PDFs serão salvos.
    * **Passo 3 (Opcional)**: Na seção **"Configurações da GRU"**, altere os dados do Órgão, UG ou Serviço, caso precise gerar boletos para uma finalidade diferente da padrão.

4.  **Inicie a automação:**
    * **Passo 4**: Clique no botão **"Iniciar Geração de GRUs"**.
    * Acompanhe o processo pela barra de progresso e pelo log de atividades.

5.  **Verifique os resultados:**
    * Ao final, um resumo da operação será exibido no log.
    * Os PDFs gerados estarão na pasta de saída que você selecionou.

## ⚠️ Aviso Legal

- Esta ferramenta é um script de automação de navegador e depende da estrutura do site do PagTesouro. Alterações no site podem fazer com que o script pare de funcionar.
- Utilize esta ferramenta de forma responsável e em conformidade com os termos de serviço do site alvo.
