import json
import pandas as pd
import sys
import os
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, 
                             QWidget, QPushButton, QLabel, QTextEdit, QFileDialog,
                             QMessageBox, QListWidget, QGroupBox, QLineEdit)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont
from openai import OpenAI


class ProcessingThread(QThread):
    """Thread para processamento em background"""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    progress = pyqtSignal(str)
    
    def __init__(self, api_key, files, prompt):
        super().__init__()
        self.api_key = api_key
        self.files = files
        self.prompt = prompt
    
    def run(self):
        try:
            self.progress.emit("Conectando com OpenAI...")
            client = OpenAI(api_key=self.api_key)
            
            self.progress.emit("Carregando arquivos Excel...")
            all_data = []
            for path in self.files:
                try:
                    df = pd.read_excel(path)
                    if df.empty:
                        continue
                    df = df.dropna(how='all')
                    all_data.append(df.to_json(orient="records"))
                except Exception as e:
                    self.error.emit(f"Erro ao ler arquivo {path}: {str(e)}")
                    return
            
            if not all_data:
                self.error.emit("Nenhum arquivo válido foi processado.")
                return
            
            dados_json = "\n\n".join(all_data)
            
            prompt = f"""
# TAREFA: FORMAÇÃO DE EQUIPES TÉCNICAS - REGRAS ABSOLUTAS

Você é um especialista em formação de equipes técnicas. Sua responsabilidade é analisar completamente os dados dos participantes e formar grupos seguindo as regras em ORDEM DE PRIORIDADE ABSOLUTA.

## DADOS DOS PARTICIPANTES:
{dados_json}

## DEMANDAS/REQUISITOS DAS EMPRESAS:
{self.prompt}

## IMPORTANTE:
- Leia atentamente o texto acima e identifique **quantas empresas diferentes foram descritas**.
- Cada empresa (ou demanda) **deve ter EXATAMENTE 3 grupos de alunos**.
- Ou seja: 1 demanda = 3 grupos | 2 demandas = 6 grupos | 3 demandas = 9 grupos, etc.
- **Você deve gerar exatamente 3 grupos para cada demanda identificada**.
- NÃO invente empresas. NÃO agrupe várias demandas em uma só.

## REGRAS DE FORMAÇÃO (EM ORDEM DE PRIORIDADE ABSOLUTA - NÃO PODEM SER QUEBRADAS):

### PRIORIDADE 1 - ESTRUTURA POR EMPRESA (OBRIGATÓRIO):
- CADA EMPRESA/DEMANDA deve ter EXATAMENTE 3 grupos para resolvê-la
- Se há múltiplas empresas/demandas, cada uma deve ter seus próprios 3 grupos
- Os grupos devem ser numerados sequencialmente (Grupo 1, 2, 3 para primeira empresa; Grupo 4, 5, 6 para segunda empresa, etc.)

### PRIORIDADE 2 - TAMANHO DOS GRUPOS (OBRIGATÓRIO):
- Cada grupo deve ter EXATAMENTE 5 alunos
- NUNCA forme grupos com 4, 6 ou qualquer outro número de integrantes

### PRIORIDADE 3 - DISTRIBUIÇÃO GEOGRÁFICA (OBRIGATÓRIO):
- Cada grupo deve ter EXATAMENTE 3 alunos do Senai de Santos
- Cada grupo deve ter EXATAMENTE 2 alunos do Senai de Cubatão
- Esta distribuição 3+2 é OBRIGATÓRIA e tem precedência sobre qualquer outra consideração

### PRIORIDADE 4 - COMPATIBILIDADE TÉCNICA E PSICOLÓGICA:
- Analise os perfis MBTI e selecione combinações que sejam compatíveis com cada demanda específica
- Garanta diversidade de perfis MBTI dentro de cada grupo
- Considere as competências técnicas e cursos dos participantes
- Equilibre as habilidades técnicas entre os grupos da mesma empresa
- Cada grupo de uma empresa deve ter competências complementares para resolver a demanda

## FORMATO DE RESPOSTA OBRIGATÓRIO (JSON VÁLIDO):

{{
  "analise_inicial": {{
    "total_santos": 0,
    "total_cubatao": 0,
    "total_participantes": 0,
    "empresas_identificadas": 0,
    "grupos_necessarios": 0,
    "viabilidade": "possível ou impossível",
    "observacoes": "explicação da viabilidade considerando múltiplas empresas"
  }},
  "empresas": [
    {{
      "nome_empresa": "Nome da Empresa",
      "problema_relatado": "Descrição do problema/demanda",
      "analise_perfis": "análise detalhada dos perfis MBTI e competências necessárias para esta empresa específica",
      "grupos": [
        {{
          "numero_global": 1,
          "numero_empresa": 1,
          "nome": "Nome do Grupo",
          "membros": [
            {{
              "nome": "Nome do Aluno",
              "instituicao": "Senai Santos ou Senai Cubatão",
              "mbti": "XXXX",
              "curso": "Nome do Curso",
              "competencias_relevantes": "competências principais para esta demanda"
            }}
          ],
          "distribuicao_verificada": "3 Santos + 2 Cubatão",
          "justificativa_composicao": "Por que estes membros foram escolhidos para trabalhar juntos nesta demanda específica",
          "adequacao_demanda": "Como este grupo contribui especificamente para resolver o problema desta empresa"
        }}
      ]
    }}
  ],
  "verificacao_final": {{
    "todos_grupos_5_membros": true,
    "todos_grupos_3santos_2cubatao": true,
    "cada_empresa_3_grupos": true,
    "total_grupos_formados": 0,
    "total_empresas_atendidas": 0,
    "conformidade_geral": "APROVADO ou REPROVADO com explicação detalhada"
  }}
}}

## EXEMPLO DE ESTRUTURA ESPERADA:
- 🏭 Empresa: MetalMecânica Alfa → Grupo 1, Grupo 2, Grupo 3
- 🚛 Empresa: TransLogística BR → Grupo 4, Grupo 5, Grupo 6  
- 🧬 Empresa: BioVida Saúde → Grupo 7, Grupo 8, Grupo 9

Responda APENAS com o JSON válido, sem texto adicional.
"""
            
            self.progress.emit("Processando com IA...")
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "system", 
                        "content": "Você é um especialista em formação de equipes técnicas. Responda APENAS com JSON válido seguindo exatamente a estrutura solicitada."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=6000,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            if not content:
                raise ValueError("Resposta vazia da API")
            
            # Parse do JSON
            try:
                resultado_json = json.loads(content)
            except json.JSONDecodeError:
                # Tentar limpar o conteúdo
                content_clean = content.strip()
                if content_clean.startswith('```json'):
                    content_clean = content_clean[7:]
                if content_clean.endswith('```'):
                    content_clean = content_clean[:-3]
                content_clean = content_clean.strip()
                resultado_json = json.loads(content_clean)
            
            self.progress.emit("Finalizando...")
            self.finished.emit(resultado_json)
            
        except Exception as e:
            self.error.emit(str(e))


class FormadorGruposApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.selected_files = []
        self.config = {}
        self.init_ui()
        self.load_config()
    
    def init_ui(self):
        """Inicializa a interface do usuário"""
        self.setWindowTitle("Formador de Grupos - SENAI")
        self.setGeometry(100, 100, 1200, 800)
        
        # Widget central
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        
        # Título
        title = QLabel("🧠 FORMADOR DE GRUPOS SENAI")
        title.setFont(QFont("Arial", 16, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # Configuração da API
        config_group = QGroupBox("⚙️ Configuração")
        config_layout = QVBoxLayout(config_group)
        
        api_layout = QHBoxLayout()
        api_layout.addWidget(QLabel("Chave API OpenAI:"))
        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.Password)
        self.api_key_input.setPlaceholderText("sk-...")
        api_layout.addWidget(self.api_key_input)
        
        save_config_btn = QPushButton("💾 Salvar Config")
        save_config_btn.clicked.connect(self.save_config)
        api_layout.addWidget(save_config_btn)
        
        config_layout.addLayout(api_layout)
        layout.addWidget(config_group)
        
        # Seleção de arquivos
        files_group = QGroupBox("📁 Arquivos Excel")
        files_layout = QVBoxLayout(files_group)
        
        files_btn_layout = QHBoxLayout()
        select_files_btn = QPushButton("📂 Selecionar Arquivos Excel")
        select_files_btn.clicked.connect(self.select_files)
        files_btn_layout.addWidget(select_files_btn)
        
        clear_files_btn = QPushButton("🗑️ Limpar Lista")
        clear_files_btn.clicked.connect(self.clear_files)
        files_btn_layout.addWidget(clear_files_btn)
        
        files_layout.addLayout(files_btn_layout)
        
        self.files_list = QListWidget()
        self.files_list.setMaximumHeight(100)
        files_layout.addWidget(self.files_list)
        
        layout.addWidget(files_group)
        
        # Prompt das empresas
        prompt_group = QGroupBox("🏢 Demandas das Empresas")
        prompt_layout = QVBoxLayout(prompt_group)
        
        # Instrução atualizada
        instruction_label = QLabel("""
📋 INSTRUÇÕES: Descreva uma ou mais empresas com suas demandas específicas.
• Cada empresa deve ter 3 grupos (5 alunos cada: 3 Santos + 2 Cubatão)
• Exemplo: "🏭 Empresa MetalMecânica: problema X" → Grupos 1, 2, 3
• Se múltiplas empresas: "🚛 LogísticaBR: problema Y" → Grupos 4, 5, 6
        """)
        instruction_label.setWordWrap(True)
        instruction_label.setStyleSheet("color: #555; font-size: 10px; margin: 5px;")
        prompt_layout.addWidget(instruction_label)
        
        self.prompt_input = QTextEdit()
        self.prompt_input.setPlaceholderText("""Exemplo de formato esperado:

🏭 **Empresa: MetalMecânica Alfa**
**Problema relatado:** Estamos enfrentando problemas sérios no monitoramento da manutenção das nossas prensas hidráulicas. A equipe não consegue identificar quais máquinas estão com manutenção em dia, quais estão com panes recorrentes, e como redistribuir a carga de trabalho para manter a produção. Precisamos de uma solução que envolva organização de dados, automação de alertas e, se possível, sugestões de reorganização operacional.

🚛 **Empresa: TransLogística BR**  
**Problema relatado:** Temos mais de 200 entregas diárias saindo de diferentes centros de distribuição. Nosso maior desafio é saber onde estão os veículos, prever atrasos e reagendar automaticamente quando há imprevistos (como pane ou acidente). Queremos uma solução tecnológica para rastreio, reorganização automática de rotas e previsão de gargalos logísticos.

🧬 **Empresa: BioVida Saúde**
**Problema relatado:** Nosso laboratório coleta centenas de exames por dia em unidades diferentes, mas o sistema não consegue registrar tudo de forma consistente. Às vezes temos exames duplicados, nomes trocados, e dificuldades para manter contato com os pacientes quando há erro. Precisamos de uma equipe capaz de entender esse fluxo, propor melhorias, automatizar o processo de triagem de exames e organizar os dados de forma confiável.""")
        self.prompt_input.setMinimumHeight(150)
        prompt_layout.addWidget(self.prompt_input)
        
        layout.addWidget(prompt_group)
        
        # Botão processar
        process_btn = QPushButton("🚀 FORMAR GRUPOS POR EMPRESA")
        process_btn.setFont(QFont("Arial", 12, QFont.Bold))
        process_btn.setMinimumHeight(40)
        process_btn.clicked.connect(self.formar_grupos)
        layout.addWidget(process_btn)
        
        # Status
        self.status_label = QLabel("Pronto")
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)
        
        # Resultado
        result_group = QGroupBox("📊 Resultado")
        result_layout = QVBoxLayout(result_group)
        
        self.output_area = QTextEdit()
        self.output_area.setFont(QFont("Courier", 9))
        result_layout.addWidget(self.output_area)
        
        layout.addWidget(result_group)
    
    def load_config(self):
        """Carrega configuração salva"""
        try:
            if os.path.exists("config.json"):
                with open("config.json", "r") as f:
                    self.config = json.load(f)
                    self.api_key_input.setText(self.config.get("openai_api_key", ""))
        except:
            pass
    
    def save_config(self):
        """Salva a configuração"""
        self.config["openai_api_key"] = self.api_key_input.text().strip()
        try:
            with open("config.json", "w") as f:
                json.dump(self.config, f)
            QMessageBox.information(self, "✅ Sucesso", "Configuração salva!")
        except Exception as e:
            QMessageBox.critical(self, "🚨 Erro", f"Erro ao salvar configuração: {str(e)}")
    
    def select_files(self):
        """Seleciona arquivos Excel"""
        files, _ = QFileDialog.getOpenFileNames(
            self, 
            "Selecionar Arquivos Excel", 
            "", 
            "Excel Files (*.xlsx *.xls)"
        )
        
        if files:
            self.selected_files.extend(files)
            self.update_files_list()
    
    def clear_files(self):
        """Limpa a lista de arquivos"""
        self.selected_files.clear()
        self.update_files_list()
    
    def update_files_list(self):
        """Atualiza a lista de arquivos na interface"""
        self.files_list.clear()
        for file_path in self.selected_files:
            self.files_list.addItem(os.path.basename(file_path))
    
    def validar_configuracao(self):
        """Valida se a configuração está correta"""
        if not self.config.get("openai_api_key"):
            QMessageBox.warning(self, "⚠️ Aviso", "Configure a chave da API OpenAI primeiro.")
            return False
        return True
    
    def formar_grupos(self):
        """Inicia o processo de formação de grupos"""
        if not self.validar_configuracao():
            return
        
        if not self.selected_files:
            QMessageBox.warning(self, "⚠️ Aviso", "Selecione pelo menos um arquivo Excel.")
            return
        
        prompt_usuario = self.prompt_input.toPlainText().strip()
        if not prompt_usuario:
            QMessageBox.warning(self, "⚠️ Aviso", "Descreva as demandas das empresas.")
            return
        
        # Iniciar processamento em thread separada
        self.thread = ProcessingThread(
            self.config["openai_api_key"],
            self.selected_files,
            prompt_usuario
        )
        self.thread.finished.connect(self.on_processing_finished)
        self.thread.error.connect(self.on_processing_error)
        self.thread.progress.connect(self.on_progress_update)
        self.thread.start()
    
    def on_progress_update(self, message):
        """Atualiza o status do processamento"""
        self.status_label.setText(message)
    
    def on_processing_finished(self, resultado_json):
        """Processa o resultado quando o processamento termina"""
        try:
            # Formatar e exibir resultado
            saida_formatada = self.formatar_resultado(resultado_json)
            self.output_area.setText(saida_formatada)
            
            # Salvar arquivo
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"resultado_grupos_{timestamp}.json"
            
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(resultado_json, f, ensure_ascii=False, indent=2)
            
            self.status_label.setText("✅ Concluído!")
            QMessageBox.information(
                self, 
                "✅ Sucesso", 
                f"Grupos gerados com sucesso!\nSalvo como: {filename}"
            )
            
        except Exception as e:
            self.on_processing_error(f"Erro ao processar resultado: {str(e)}")
    
    def on_processing_error(self, error_message):
        """Trata erros do processamento"""
        self.status_label.setText("❌ Erro")
        QMessageBox.critical(self, "🚨 Erro", error_message)
    
    def formatar_resultado(self, resultado_json):
        """Formata o resultado JSON em texto legível"""
        saida = "🧠 RESULTADO DA FORMAÇÃO DE GRUPOS POR EMPRESA\n"
        saida += "=" * 70 + "\n\n"
        
        try:
            # Análise inicial
            analise_inicial = resultado_json.get("analise_inicial", {})
            saida += "📊 ANÁLISE INICIAL DOS DADOS:\n"
            saida += f"👥 Total Santos: {analise_inicial.get('total_santos', 'N/A')}\n"
            saida += f"👥 Total Cubatão: {analise_inicial.get('total_cubatao', 'N/A')}\n"
            saida += f"👥 Total Participantes: {analise_inicial.get('total_participantes', 'N/A')}\n"
            saida += f"🏢 Empresas Identificadas: {analise_inicial.get('empresas_identificadas', 'N/A')}\n"
            saida += f"👥 Grupos Necessários: {analise_inicial.get('grupos_necessarios', 'N/A')}\n"
            saida += f"✅ Viabilidade: {analise_inicial.get('viabilidade', 'N/A')}\n"
            saida += f"📝 Observações: {analise_inicial.get('observacoes', 'N/A')}\n\n"
            
            # Empresas e seus grupos
            empresas = resultado_json.get("empresas", [])
            
            if not empresas:
                saida += "❌ NENHUMA EMPRESA FOI PROCESSADA\n"
                return saida
            
            for idx_empresa, empresa in enumerate(empresas, 1):
                nome_empresa = empresa.get("nome_empresa", f"Empresa {idx_empresa}")
                problema = empresa.get("problema_relatado", "Não especificado")
                analise_perfis = empresa.get("analise_perfis", "Não fornecida")
                
                saida += f"🏢 EMPRESA {idx_empresa}: {nome_empresa}\n"
                saida += "=" * 70 + "\n"
                saida += f"🎯 PROBLEMA RELATADO:\n{problema}\n\n"
                saida += f"🧩 ANÁLISE DE PERFIS E COMPETÊNCIAS:\n{analise_perfis}\n\n"
                
                # Grupos da empresa
                grupos = empresa.get("grupos", [])
                saida += f"👥 GRUPOS FORMADOS PARA ESTA EMPRESA ({len(grupos)} grupos):\n"
                saida += "-" * 50 + "\n"
                
                for grupo in grupos:
                    num_global = grupo.get('numero_global', '?')
                    num_empresa = grupo.get('numero_empresa', '?')
                    nome_grupo = grupo.get('nome', 'Sem nome')
                    
                    saida += f"\n🔹 GRUPO {num_global} (Grupo {num_empresa} da empresa) - {nome_grupo}\n"
                    saida += f"📊 Distribuição: {grupo.get('distribuicao_verificada', 'Não verificada')}\n"
                    saida += f"🎯 Adequação à Demanda: {grupo.get('adequacao_demanda', 'Não informada')}\n"
                    saida += f"💡 Justificativa: {grupo.get('justificativa_composicao', 'Não fornecida')}\n"
                    saida += "\n👥 MEMBROS:\n"
                    
                    membros = grupo.get("membros", [])
                    santos_count = 0
                    cubatao_count = 0
                    
                    for membro in membros:
                        nome = membro.get("nome", "Desconhecido")
                        inst = membro.get("instituicao", "Não especificada")
                        mbti = membro.get("mbti", "N/A")
                        curso = membro.get("curso", "Não especificado")
                        competencias = membro.get("competencias_relevantes", "N/A")
                        
                        # Contar distribuição e definir ícone
                        inst_lower = str(inst).lower()
                        if "santos" in inst_lower:
                            icone = "🟢"
                            santos_count += 1
                        elif "cubatão" in inst_lower or "cubatao" in inst_lower:
                            icone = "🔵"
                            cubatao_count += 1
                        else:
                            icone = "⚪"
                        
                        saida += f"  {icone} {nome}\n"
                        saida += f"     🏫 {inst} | 🧠 {mbti} | 📚 {curso}\n"
                        saida += f"     🛠️ Competências: {competencias}\n"
                    
                    # Verificação da distribuição do grupo
                    total_membros = len(membros)
                    saida += f"\n📈 VERIFICAÇÃO: {santos_count} Santos + {cubatao_count} Cubatão = {total_membros} total\n"
                    
                    if santos_count == 3 and cubatao_count == 2 and total_membros == 5:
                        saida += "✅ GRUPO CONFORME ÀS REGRAS\n"
                    else:
                        saida += "❌ GRUPO NÃO CONFORME - VERIFIQUE AS REGRAS\n"
                    
                    saida += "-" * 40 + "\n"
                
                saida += "\n" + "=" * 70 + "\n\n"
            
            # Verificação final
            verificacao = resultado_json.get("verificacao_final", {})
            saida += "🔍 VERIFICAÇÃO FINAL GERAL:\n"
            saida += f"✅ Todos os grupos têm 5 membros: {verificacao.get('todos_grupos_5_membros', 'N/A')}\n"
            saida += f"✅ Todos os grupos têm 3 Santos + 2 Cubatão: {verificacao.get('todos_grupos_3santos_2cubatao', 'N/A')}\n"
            saida += f"✅ Cada empresa tem 3 grupos: {verificacao.get('cada_empresa_3_grupos', 'N/A')}\n"
            saida += f"✅ Total de grupos formados: {verificacao.get('total_grupos_formados', 'N/A')}\n"
            saida += f"✅ Total de empresas atendidas: {verificacao.get('total_empresas_atendidas', 'N/A')}\n"
            saida += f"🏆 Conformidade Geral: {verificacao.get('conformidade_geral', 'N/A')}\n"
            
        except Exception as e:
            saida += f"\n❌ ERRO AO FORMATAR RESULTADO: {str(e)}\n"
            saida += f"Dados brutos: {json.dumps(resultado_json, ensure_ascii=False, indent=2)}"
        
        return saida


def main():
    # Verificar dependências antes de criar a aplicação
    try:
        import openai
        import pandas as pd
        from PyQt5.QtWidgets import QApplication
    except ImportError as e:
        print(f"❌ Erro: Biblioteca necessária não encontrada: {e}")
        print("\n📦 Instale as dependências com:")
        print("pip install openai pandas PyQt5 openpyxl")
        input("Pressione Enter para sair...")
        return
    
    app = QApplication(sys.argv)
    window = FormadorGruposApp()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()