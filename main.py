# -*- coding: utf-8 -*-

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import queue
import os
import time
import re
from datetime import datetime, timedelta
import pandas as pd
from pycpfcnpj import cpfcnpj

# Importações do Selenium
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains

# --- LÓgica de Automação (SELENIUM) ---

def configurar_driver(pasta_saida_pdfs, headless=True):
    """Configura e inicializa o WebDriver do Chrome com as opções desejadas."""
    download_path = os.path.abspath(pasta_saida_pdfs)
    if not os.path.exists(download_path):
        os.makedirs(download_path)
    
    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--window-size=1920,1080")
    
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("start-maximized")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option("useAutomationExtension", False)
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

    prefs = {
        "download.default_directory": download_path,
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "plugins.always_open_pdf_externally": True
    }
    chrome_options.add_experimental_option('prefs', prefs)

    service = ChromeService()
    try:
        driver = webdriver.Chrome(service=service, options=chrome_options)
        return driver
    except Exception as e:
        raise Exception(f"Erro ao iniciar o WebDriver: {e}\nVerifique se o ChromeDriver está instalado e acessível.")

def aguardar_download_e_renomear(pasta_download, nome_final_pdf, log_callback, timeout=45):
    """Aguarda a conclusão do download de um PDF e o renomeia."""
    log_callback(f"Aguardando download na pasta '{os.path.basename(pasta_download)}'...")
    nome_original = "boleto_gru.pdf"
    caminho_original = os.path.join(pasta_download, nome_original)
    caminho_final = os.path.join(pasta_download, nome_final_pdf)

    if os.path.exists(caminho_original): os.remove(caminho_original)
    if os.path.exists(caminho_final): os.remove(caminho_final)
        
    seconds = 0
    while seconds < timeout:
        if os.path.exists(caminho_original):
            initial_size = os.path.getsize(caminho_original)
            time.sleep(1.5)
            final_size = os.path.getsize(caminho_original)
            if initial_size == final_size and initial_size > 0:
                log_callback("Download concluído. Renomeando arquivo...")
                os.rename(caminho_original, caminho_final)
                log_callback(f"✓ PDF salvo como: {nome_final_pdf}")
                return True
        time.sleep(1)
        seconds += 1
    
    log_callback(f"AVISO: O download do arquivo '{nome_original}' não foi concluído no tempo esperado.")
    return False

def wait_for_element_interactable(driver, locator, timeout=20):
    """Aguarda um elemento se tornar clicável e o retorna."""
    wait = WebDriverWait(driver, timeout)
    try:
        return wait.until(EC.element_to_be_clickable(locator))
    except Exception:
        return None

def simulate_human_typing(element, text):
    """Simula a digitação humana em um elemento."""
    import random
    for char in str(text):
        element.send_keys(char)
        time.sleep(random.uniform(0.05, 0.1))

def click_and_fill_humanly(driver, locator, value, timeout=20):
    """Clica e preenche um campo de forma humanizada."""
    element = wait_for_element_interactable(driver, locator, timeout)
    if not element:
        raise Exception(f"Elemento {locator} não se tornou interagível a tempo.")
    driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
    time.sleep(0.5)
    ActionChains(driver).move_to_element(element).click().perform()
    time.sleep(0.3)
    element.clear()
    simulate_human_typing(element, value)
    element.send_keys(Keys.TAB)
    time.sleep(0.5)

def gerar_grus_process(caminho_arquivo_entrada, pasta_saida_pdfs, log_callback, config_gru):
    """Função principal que executa a automação de geração de GRUs."""
    log_callback("Iniciando processo de geração de GRUs...")
    driver = None
    falhas = []
    sucessos = 0

    try:
        log_callback(f"Lendo arquivo de dados: {os.path.basename(caminho_arquivo_entrada)}")
        try:
            if caminho_arquivo_entrada.lower().endswith('.csv'):
                df = pd.read_csv(caminho_arquivo_entrada, sep=';', decimal=',', dtype={'CPF': str})
            elif caminho_arquivo_entrada.lower().endswith(('.xls', '.xlsx')):
                df = pd.read_excel(caminho_arquivo_entrada, dtype={'CPF': str})
            else:
                raise ValueError("Formato de arquivo não suportado. Use .csv ou .xlsx")
        except Exception as e:
            log_callback(f"ERRO ao ler o arquivo de entrada: {e}")
            return

        total_arquivos = len(df)
        log_callback(f"Total de {total_arquivos} GRUs para gerar.")
        log_callback(('progress', 0, total_arquivos))

        driver = configurar_driver(pasta_saida_pdfs, headless=True)
        wait = WebDriverWait(driver, 30)
        
        # Usa os dados da configuração passada como argumento
        URL_PAGTESOURO = 'https://pagtesouro.tesouro.gov.br/portal-gru/#/pagamento-gru'
        CODIGO_ORGAO = config_gru["codigo_orgao"]
        TEXTO_ORGAO = config_gru["texto_orgao"]
        CODIGO_UG = config_gru["codigo_ug"]
        TEXTO_UG = config_gru["texto_ug"]
        CODIGO_SERVICO = config_gru["codigo_servico"]
        TEXTO_SERVICO = config_gru["texto_servico"]

        for index, row in df.iterrows():
            log_callback(f"\n--- Processando {index + 1}/{total_arquivos}: {row.get('Nome', 'N/A')} ---")
            log_callback(('progress', index, total_arquivos))

            try:
                # --- Tratamento robusto dos dados ---
                cpf_bruto = str(row['CPF']).strip()
                cpf_numerico = ''.join(re.findall(r'\d', cpf_bruto))
                cpf_formatado = cpf_numerico.zfill(11) # Adiciona zeros à esquerda se necessário
                
                nome = str(row['Nome']).strip()
                valor = f"{float(row['Valor']):.2f}".replace('.', ',') # Força duas casas decimais
                
                if not cpfcnpj.validate(cpf_formatado):
                    log_callback(f"ERRO: CPF inválido após formatação: {cpf_formatado}. Pulando.")
                    falhas.append(f"{nome} ({cpf_bruto}) - CPF Inválido")
                    continue
                
                driver.get(URL_PAGTESOURO)
                wait.until(lambda d: d.execute_script('return document.readyState') == 'complete')

                log_callback("Preenchendo Página 1: Órgão, UG e Serviço...")
                orgao_select = wait_for_element_interactable(driver, (By.CSS_SELECTOR, 'br-select[name="orgao"] ng-select'))
                orgao_select.click()
                orgao_input = wait_for_element_interactable(driver, (By.CSS_SELECTOR, 'br-select[name="orgao"] input[type="text"]'))
                simulate_human_typing(orgao_input, CODIGO_ORGAO)
                wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[contains(@class, 'ng-option')]//span[contains(text(), '{TEXTO_ORGAO}')]"))).click()
                wait.until(EC.invisibility_of_element_located((By.CSS_SELECTOR, ".ng-dropdown-panel")))

                ug_select = wait_for_element_interactable(driver, (By.CSS_SELECTOR, 'br-select[name="ug"] ng-select'))
                ug_select.click()
                ug_input = wait_for_element_interactable(driver, (By.CSS_SELECTOR, 'br-select[name="ug"] input[type="text"]'))
                simulate_human_typing(ug_input, CODIGO_UG)
                wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[contains(@class, 'ng-option')]//span[contains(text(), '{TEXTO_UG}')]"))).click()
                wait.until(EC.invisibility_of_element_located((By.CSS_SELECTOR, ".ng-dropdown-panel")))

                servico_select = wait_for_element_interactable(driver, (By.CSS_SELECTOR, 'br-select[name="servico"] ng-select'))
                servico_select.click()
                servico_input = wait_for_element_interactable(driver, (By.CSS_SELECTOR, 'br-select[name="servico"] input[type="text"]'))
                simulate_human_typing(servico_input, CODIGO_SERVICO)
                wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[contains(@class, 'ng-option')]//span[contains(text(), '{TEXTO_SERVICO}')]"))).click()
                wait.until(EC.invisibility_of_element_located((By.CSS_SELECTOR, ".ng-dropdown-panel")))
                time.sleep(0.5)

                avancar_btn = wait_for_element_interactable(driver, (By.XPATH, "//button[contains(text(), 'Avançar')]"))
                avancar_btn.click()
                
                wait.until(lambda d: d.execute_script('return document.readyState') == 'complete')
                time.sleep(1)
                
                log_callback("Preenchendo Página 2...")
                CPF_LOCATOR = (By.CSS_SELECTOR, 'br-input#cpfCnpjContribuinte input')
                NOME_LOCATOR = (By.CSS_SELECTOR, 'br-input#nomeContribuinte input')
                VALOR_LOCATOR = (By.CSS_SELECTOR, 'br-input#valorPrincipal input')
                VENCIMENTO_LOCATOR = (By.CSS_SELECTOR, 'br-date-picker#vencimento input')
                
                click_and_fill_humanly(driver, CPF_LOCATOR, cpf_formatado)
                
                if not wait_for_element_interactable(driver, NOME_LOCATOR, timeout=20):
                     raise Exception("Formulário não foi liberado após a validação do CPF.")
                
                click_and_fill_humanly(driver, NOME_LOCATOR, nome)
                click_and_fill_humanly(driver, VALOR_LOCATOR, valor)

                try:
                    data_vencimento = (datetime.now() + timedelta(days=15)).strftime('%d/%m/%Y')
                    click_and_fill_humanly(driver, VENCIMENTO_LOCATOR, data_vencimento)
                except Exception:
                    log_callback("AVISO: O campo 'Vencimento' foi pulado.")
                    pass

                iniciar_pagamento_button = wait_for_element_interactable(driver, (By.XPATH, "//button[contains(text(), 'Iniciar Pagamento')]"))
                ActionChains(driver).move_to_element(iniciar_pagamento_button).click().perform()

                iframe_locator = (By.CSS_SELECTOR, "iframe.iframe-epag")
                wait.until(EC.frame_to_be_available_and_switch_to_it(iframe_locator))

                boleto_locator = (By.XPATH, "//a[contains(@class, 'meio-pagamento-a') and normalize-space(.) = 'Boleto GRU']")
                boleto_option = wait_for_element_interactable(driver, boleto_locator)
                ActionChains(driver).move_to_element(boleto_option).click().perform()
                time.sleep(1)

                pagar_locator = (By.XPATH, "//a[normalize-space(.)='Pagar']")
                pagar_button = wait_for_element_interactable(driver, pagar_locator)
                pagar_button.click()
                
                nome_sanitizado = re.sub(r'[\\/*?:"<>|]', "", nome).replace(' ', '_')
                nome_final_pdf = f"{cpf_formatado}_{nome_sanitizado}.pdf"
                aguardar_download_e_renomear(os.path.abspath(pasta_saida_pdfs), nome_final_pdf, log_callback)

                log_callback("Fechando o modal...")
                fechar_locator = (By.XPATH, "//button[normalize-space(.)='Fechar']")
                fechar_button = wait_for_element_interactable(driver, fechar_locator)
                if fechar_button:
                    fechar_button.click()
                
                driver.switch_to.default_content()
                time.sleep(1)
                sucessos += 1

            except Exception as e:
                log_callback(f"!!!!!!!! ERRO ao processar para {nome} !!!!!!!!")
                log_callback(f"Detalhe: {str(e).splitlines()[0]}")
                falhas.append(f"{nome} ({cpf_bruto})")
                continue

        log_callback(('progress', total_arquivos, total_arquivos))

    except Exception as e:
        log_callback(f"\n!!!!!!!! OCORREU UM ERRO GERAL !!!!!!!!")
        log_callback(f"Detalhe: {str(e).splitlines()[0]}")
    finally:
        if driver:
            driver.quit()
        
        log_callback("\n" + "="*50)
        log_callback("--- RESUMO DA OPERAÇÃO ---")
        log_callback(f"Sucessos: {sucessos}")
        log_callback(f"Falhas: {len(falhas)}")
        if falhas:
            log_callback("\nRegistros que falharam:")
            for f in falhas:
                log_callback(f"- {f}")
        log_callback("="*50)
        log_callback("\n--- Processo finalizado! ---")


# --- Classe da Interface Gráfica (GUI) ---

class GeradorApp(tk.Tk):
    """Classe principal da aplicação com interface gráfica Tkinter."""
    def __init__(self):
        super().__init__()
        self.title("Gerador de GRUs - PagTesouro")
        self.geometry("800x750") # Janela maior para os novos campos

        # Variáveis para os campos de configuração da GRU
        self.codigo_orgao_var = tk.StringVar(value='26421')
        self.texto_orgao_var = tk.StringVar(value='26421 - INST.FED.DE EDUC.,CIENC.E TEC.DE RONDONIA')
        self.codigo_ug_var = tk.StringVar(value='158343')
        self.texto_ug_var = tk.StringVar(value='158343 - INST.FED.RONDONIA/CAMPUS ARIQUEMES-RO')
        self.codigo_servico_var = tk.StringVar(value='020886')
        self.texto_servico_var = tk.StringVar(value='020886 - TICKET ALIMENTAÇÃO')

        self.log_queue = queue.Queue()
        self.create_widgets()
        self.process_log_queue()

    def create_widgets(self):
        """Cria e organiza os widgets na janela principal."""
        main_frame = ttk.Frame(self, padding="10")
        main_frame.pack(fill="both", expand=True)

        # --- Frame 1: Arquivo de Entrada ---
        input_frame = ttk.LabelFrame(main_frame, text="1. Arquivo de Dados de Entrada", padding="10")
        input_frame.pack(fill="x", expand=True)
        
        instrucoes_texto = (
            "Instruções: O arquivo deve conter as colunas 'CPF', 'Nome' e 'Valor'.\n"
            "O Excel remove zeros à esquerda do CPF, mas o robô corrige isso automaticamente.\n"
            "Use o botão 'Download Modelo' para obter um arquivo Excel pré-formatado."
        )
        ttk.Label(input_frame, text=instrucoes_texto, justify=tk.LEFT, foreground="gray40").grid(row=0, column=0, columnspan=3, sticky="w", padx=5, pady=5)
        ttk.Button(input_frame, text="Download Modelo XLSX", command=self.download_modelo_xlsx).grid(row=1, column=0, sticky="w", padx=5, pady=10)
        ttk.Label(input_frame, text="Arquivo de Dados:").grid(row=2, column=0, sticky="w", padx=5, pady=5)
        self.caminho_arquivo_var = tk.StringVar()
        ttk.Label(input_frame, textvariable=self.caminho_arquivo_var, foreground="blue", wraplength=400).grid(row=2, column=1, sticky="ew", padx=5, pady=5)
        ttk.Button(input_frame, text="Selecionar Arquivo...", command=self.selecionar_arquivo).grid(row=2, column=2, padx=5, pady=5)
        input_frame.columnconfigure(1, weight=1)

        # --- Frame 2: Pasta de Saída ---
        output_frame = ttk.LabelFrame(main_frame, text="2. Pasta de Saída", padding="10")
        output_frame.pack(fill="x", expand=True, pady=10)
        ttk.Label(output_frame, text="Salvar PDFs em:").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.pasta_saida_var = tk.StringVar()
        ttk.Label(output_frame, textvariable=self.pasta_saida_var, foreground="blue", wraplength=400).grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        ttk.Button(output_frame, text="Selecionar Pasta...", command=self.selecionar_pasta_saida).grid(row=0, column=2, padx=5, pady=5)
        output_frame.columnconfigure(1, weight=1)

        # --- Frame 3: Configurações da GRU (NOVO) ---
        config_frame = ttk.LabelFrame(main_frame, text="3. Configurações da GRU (Editável)", padding="10")
        config_frame.pack(fill="x", expand=True, pady=10)
        
        ttk.Label(config_frame, text="Código Órgão:").grid(row=0, column=0, sticky="w", padx=5, pady=2)
        ttk.Entry(config_frame, textvariable=self.codigo_orgao_var).grid(row=0, column=1, sticky="ew", padx=5, pady=2)
        ttk.Label(config_frame, text="Texto de Validação Órgão:").grid(row=1, column=0, sticky="w", padx=5, pady=2)
        ttk.Entry(config_frame, textvariable=self.texto_orgao_var).grid(row=1, column=1, sticky="ew", padx=5, pady=2)

        ttk.Label(config_frame, text="Código UG:").grid(row=2, column=0, sticky="w", padx=5, pady=2)
        ttk.Entry(config_frame, textvariable=self.codigo_ug_var).grid(row=2, column=1, sticky="ew", padx=5, pady=2)
        ttk.Label(config_frame, text="Texto de Validação UG:").grid(row=3, column=0, sticky="w", padx=5, pady=2)
        ttk.Entry(config_frame, textvariable=self.texto_ug_var).grid(row=3, column=1, sticky="ew", padx=5, pady=2)

        ttk.Label(config_frame, text="Código Serviço:").grid(row=4, column=0, sticky="w", padx=5, pady=2)
        ttk.Entry(config_frame, textvariable=self.codigo_servico_var).grid(row=4, column=1, sticky="ew", padx=5, pady=2)
        ttk.Label(config_frame, text="Texto de Validação Serviço:").grid(row=5, column=0, sticky="w", padx=5, pady=2)
        ttk.Entry(config_frame, textvariable=self.texto_servico_var).grid(row=5, column=1, sticky="ew", padx=5, pady=2)
        
        config_frame.columnconfigure(1, weight=1)

        # --- Frame 4: Executar ---
        action_frame = ttk.LabelFrame(main_frame, text="4. Executar Automação", padding="10")
        action_frame.pack(fill="x", expand=True)
        self.start_button = ttk.Button(action_frame, text="Iniciar Geração de GRUs", command=self.iniciar_automacao, style="Accent.TButton")
        self.start_button.pack(pady=10)

        # --- Frame 5: Progresso ---
        progress_frame = ttk.LabelFrame(main_frame, text="5. Progresso", padding="10")
        progress_frame.pack(fill="x", expand=True, pady=5)
        self.progress_label_var = tk.StringVar(value="Aguardando início...")
        self.progress_label = ttk.Label(progress_frame, textvariable=self.progress_label_var)
        self.progress_label.pack(side="left", padx=5)
        self.progress_bar = ttk.Progressbar(progress_frame, orient="horizontal", length=300, mode="determinate")
        self.progress_bar.pack(side="left", fill="x", expand=True, padx=5)

        # --- Frame 6: Log ---
        log_frame = ttk.LabelFrame(main_frame, text="Log de Atividades", padding="10")
        log_frame.pack(fill="both", expand=True, pady=10)
        self.log_area = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, height=10, bg="black", fg="white")
        self.log_area.pack(fill="both", expand=True)
        self.log_area.configure(state='disabled')

    def selecionar_arquivo(self):
        """Abre um diálogo para o usuário selecionar o arquivo de entrada."""
        filepath = filedialog.askopenfilename(
            title="Selecione o arquivo de dados",
            filetypes=[("Arquivos de Planilha", "*.csv *.xlsx *.xls"), ("Todos os arquivos", "*.*")]
        )
        if filepath:
            self.caminho_arquivo_var.set(filepath)

    def selecionar_pasta_saida(self):
        """Abre um diálogo para o usuário selecionar a pasta de destino dos PDFs."""
        pasta = filedialog.askdirectory(title="Selecione a pasta para salvar os PDFs gerados")
        if pasta:
            self.pasta_saida_var.set(pasta)

    def download_modelo_xlsx(self):
        """Cria e salva um arquivo de modelo .xlsx formatado."""
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")], initialfile="modelo_gru.xlsx")
        if path:
            try:
                df = pd.DataFrame({'CPF': ['01234567890'], 'Nome': ['Nome Completo Exemplo'], 'Valor': [123.45]})
                writer = pd.ExcelWriter(path, engine='xlsxwriter')
                df.to_excel(writer, sheet_name='Dados', index=False)
                workbook = writer.book
                worksheet = writer.sheets['Dados']
                cpf_format = workbook.add_format({'num_format': '@'})
                worksheet.set_column('A:A', 15, cpf_format)
                worksheet.set_column('B:B', 30)
                valor_format = workbook.add_format({'num_format': '#,##0.00'})
                worksheet.set_column('C:C', 12, valor_format)
                writer.close()
                messagebox.showinfo("Sucesso", f"Modelo XLSX formatado salvo em: {path}")
            except ImportError:
                messagebox.showerror("Erro de Dependência", "A biblioteca 'xlsxwriter' é necessária para criar modelos formatados.\n\nPor favor, instale-a com: pip install xlsxwriter")
            except Exception as e:
                messagebox.showerror("Erro ao Salvar", f"Não foi possível salvar o arquivo: {e}")

    def log_message(self, message):
        """Adiciona uma mensagem à fila de logs para ser processada pela thread principal."""
        self.log_queue.put(message)

    def process_log_queue(self):
        """Processa mensagens da fila de log e atualiza a GUI."""
        try:
            while True:
                message = self.log_queue.get_nowait()
                if isinstance(message, tuple) and message[0] == 'progress':
                    _, current, total = message
                    self.update_progress(current, total)
                else:
                    self.log_area.configure(state='normal')
                    self.log_area.insert(tk.END, str(message) + '\n')
                    self.log_area.configure(state='disabled')
                    self.log_area.see(tk.END)
        except queue.Empty:
            pass
        finally:
            self.after(100, self.process_log_queue)

    def update_progress(self, current, total):
        """Atualiza a barra e o rótulo de progresso."""
        if total > 0:
            self.progress_bar['maximum'] = total
            self.progress_bar['value'] = current
            self.progress_label_var.set(f"{current} / {total} processados")
        else:
            self.progress_label_var.set("Aguardando início...")
            self.progress_bar['value'] = 0

    def iniciar_automacao(self):
        """Valida as entradas e inicia a automação em uma nova thread."""
        arquivo_entrada = self.caminho_arquivo_var.get().strip()
        pasta_saida = self.pasta_saida_var.get().strip()

        if not all([arquivo_entrada, pasta_saida]):
            messagebox.showerror("Erro de Validação", "Selecione o arquivo de entrada e a pasta de saída.")
            return
        
        # Coleta os dados de configuração da GRU da interface
        config_gru = {
            "codigo_orgao": self.codigo_orgao_var.get().strip(),
            "texto_orgao": self.texto_orgao_var.get().strip(),
            "codigo_ug": self.codigo_ug_var.get().strip(),
            "texto_ug": self.texto_ug_var.get().strip(),
            "codigo_servico": self.codigo_servico_var.get().strip(),
            "texto_servico": self.texto_servico_var.get().strip(),
        }
        
        # Validação simples para os novos campos
        if not all(config_gru.values()):
            messagebox.showerror("Erro de Validação", "Todos os campos de 'Configurações da GRU' devem ser preenchidos.")
            return

        self.start_button.config(state="disabled", text="Processando...")
        self.log_area.configure(state='normal')
        self.log_area.delete('1.0', tk.END)
        self.log_area.configure(state='disabled')
        self.update_progress(0, 0)

        thread = threading.Thread(
            target=gerar_grus_process, 
            args=(arquivo_entrada, pasta_saida, self.log_message, config_gru) # Passa a configuração
        )
        thread.daemon = True
        thread.start()
        self.monitor_thread(thread)

    def monitor_thread(self, thread):
        """Verifica se a thread de automação terminou para reativar o botão."""
        if thread.is_alive():
            self.after(200, lambda: self.monitor_thread(thread))
        else:
            self.start_button.config(state="normal", text="Iniciar Geração de GRUs")

# --- Ponto de Entrada da Aplicação ---
if __name__ == "__main__":
    app = GeradorApp()
    style = ttk.Style(app)
    style.configure("Accent.TButton", font=("TkDefaultFont", 10, "bold"), foreground="blue")
    app.mainloop()
