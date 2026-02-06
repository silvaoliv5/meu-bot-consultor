import pandas as pd
import io
import matplotlib
# Força o Matplotlib a não tentar abrir uma janela (essencial para servidores)
matplotlib.use('Agg') 
import matplotlib.pyplot as plt
import seaborn as sns
from groq import Groq
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from gtts import gTTS
from fpdf import FPDF
import os

# --- CONFIGURAÇÕES VIA AMBIENTE (RENDER) ---
# No Render, você vai cadastrar essas chaves na aba "Environment"
TG_TOKEN = os.getenv("TG_TOKEN")
GROQ_KEY = os.getenv("GROQ_KEY")

client = Groq(api_key=GROQ_KEY)

async def consultoria_360(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("💎 Consultoria Premium iniciada... Processando sua planilha!")

    file = await update.message.document.get_file()
    file_bytes = await file.download_as_bytearray()

    try:
        # 1. LEITURA DOS DADOS
        ext = update.message.document.file_name.split('.')[-1].lower()
        if ext == 'csv':
            df = pd.read_csv(io.BytesIO(file_bytes))
        else:
            df = pd.read_excel(io.BytesIO(file_bytes))
        
        # 2. GRÁFICO AUTOMÁTICO
        cols_num = df.select_dtypes(include=['number']).columns.tolist()
        cols_txt = df.select_dtypes(include=['object']).columns.tolist()

        plot_buffer = io.BytesIO()
        if len(cols_num) > 0 and len(cols_txt) > 0:
            plt.figure(figsize=(10, 6))
            eixo_x = cols_txt[0]
            eixo_y = cols_num[-1]
            df.groupby(eixo_x)[eixo_y].sum().sort_values(ascending=False).head(10).plot(kind='bar', color='#2ecc71')
            plt.title(f'Analise: {eixo_y} por {eixo_x}')
            plt.xticks(rotation=45)
            plt.tight_layout()
            plt.savefig(plot_buffer, format='png')
            plot_buffer.seek(0)
            plt.close()

        # 3. CONSULTORIA IA (MODELO LLAMA 3.3 70B)
        resumo_ia = f"Colunas: {df.columns.tolist()}. Amostra: {df.head(3).to_string()}"
        prompt = (
            "Aja como um consultor de negocios focado em lucro. "
            "Seja direto e motivador. Analise os dados e de 3 acoes praticas. "
            f"DADOS: {resumo_ia}"
        )
        response = client.chat.completions.create(messages=[{"role": "user", "content": prompt}], model="llama-3.3-70b-versatile")
        texto_final = response.choices[0].message.content

        # 4. ÁUDIO (gTTS)
        tts = gTTS(texto_final, lang='pt', tld='com.br')
        audio_buffer = io.BytesIO()
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)

        # 5. PDF (Limpando caracteres para evitar erro de encoding no servidor)
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", 'B', 16)
        pdf.cell(200, 10, "Relatorio de Gestao Estrategica", ln=True, align='C')
        pdf.ln(10)
        pdf.set_font("Arial", size=11)
        # Remove caracteres que o PDF simples não aceita
        texto_limpo = texto_final.encode('ascii', 'ignore').decode('ascii')
        pdf.multi_cell(0, 8, texto_limpo)
        pdf_bytes = pdf.output(dest='S').encode('latin-1', 'ignore')
        pdf_buffer = io.BytesIO(pdf_bytes)

        # 6. ENTREGA PARA O CLIENTE
        if plot_buffer.getbuffer().nbytes > 0:
            await update.message.reply_photo(photo=plot_buffer, caption="Aqui esta seu grafico de desempenho.")
        
        await update.message.reply_voice(voice=audio_buffer, caption="Ouca o resumo da consultoria.")
        
        pdf_buffer.name = "Relatorio_Consultoria.pdf"
        await update.message.reply_document(document=pdf_buffer, caption="Seu relatorio profissional em PDF.")

    except Exception as e:
        await update.message.reply_text(f"Ocorreu um erro: {e}")

if __name__ == '__main__':
    # No Render, ele usa o Token que você cadastrou na aba Environment
    if not TG_TOKEN:
        print("ERRO: TG_TOKEN nao encontrado nas variaveis de ambiente!")
    else:
        app = Application.builder().token(TG_TOKEN).build()
        app.add_handler(MessageHandler(filters.Document.ALL, consultoria_360))
        print("🚀 Bot em execucao na Nuvem!")
        app.run_polling()