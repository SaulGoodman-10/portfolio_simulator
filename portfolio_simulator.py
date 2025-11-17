import yaml
import pandas as pd
import yfinance as yf
import matplotlib.pyplot as plt
import os

# Nome del file YAML da cui leggere i dati del portafoglio
PORTFOLIO_FILE = 'portfolio.yaml'
# Rimosso PLOT_FILE poiché il grafico verrà mostrato interattivamente.

def load_portfolio(filepath):
    """Carica i dati del portafoglio dal file YAML."""
    try:
        with open(filepath, 'r', encoding='utf-8') as file:
            data = yaml.safe_load(file)
            if 'investments' not in data or not data['investments']:
                raise ValueError("Il file YAML è vuoto o manca la chiave 'investments'.")
            return data['investments']
    except FileNotFoundError:
        print(f"Errore: File '{filepath}' non trovato. Assicurati che esista.")
        return None
    except yaml.YAMLError as e:
        print(f"Errore nella lettura del file YAML: {e}")
        return None
    except ValueError as e:
        print(f"Errore di struttura del portafoglio: {e}")
        return None

def fetch_current_prices(tickers):
    """Recupera le quotazioni attuali utilizzando yfinance."""
    print("\n--- 1. Recupero delle quotazioni di mercato attuali... ---")
    try:
        # yf.download scarica i dati storici, ma usiamo period='1d' e interval='1m'
        # per ottenere il prezzo più recente come proxy per la quotazione attuale.
        # Auto_adjust=True per avere prezzi aggiustati se necessario.
        data = yf.download(
            tickers, 
            period="1d", 
            interval="1m", 
            prepost=False, 
            threads=True, 
            proxy=None, 
            auto_adjust=True
        )
        
        current_prices = {}
        
        # Se c'è un solo ticker, data è un DataFrame
        if isinstance(data, pd.DataFrame) and len(tickers) == 1:
            if not data.empty:
                current_prices[tickers[0]] = data['Close'].iloc[-1]
            else:
                current_prices[tickers[0]] = None
                
        # Se ci sono più ticker, data è un MultiIndex DataFrame
        elif isinstance(data, pd.DataFrame) and 'Close' in data.columns:
             # Caso in cui yfinance restituisce una singola serie di 'Close'
             for ticker in tickers:
                 if ticker in data.index:
                      current_prices[ticker] = data['Close'].iloc[-1]
                 else:
                      current_prices[ticker] = None
        
        elif isinstance(data, pd.DataFrame) and isinstance(data.columns, pd.MultiIndex) and 'Close' in data.columns.get_level_values(0):
            # Caso standard MultiIndex (Close, High, Low...)
            for ticker in tickers:
                if ticker in data['Close']:
                    current_prices[ticker] = data['Close'][ticker].iloc[-1]
                else:
                    current_prices[ticker] = None
        
        # Gestione dei ticker non trovati o non quotati
        for ticker in tickers:
            if ticker not in current_prices or current_prices[ticker] is None or pd.isna(current_prices[ticker]):
                print(f"AVVISO: Impossibile trovare la quotazione attuale per {ticker}. Prezzo impostato a 0.")
                current_prices[ticker] = 0.0

        print("--- Quotazioni recuperate con successo. ---")
        return current_prices

    except Exception as e:
        print(f"Errore durante il recupero delle quotazioni: {e}")
        return {ticker: 0.0 for ticker in tickers} # Ritorna 0.0 per evitare crash

def analyze_portfolio(investments, current_prices):
    """Esegue l'analisi del portafoglio."""
    print("\n--- 2. Analisi delle performance... ---")
    
    # Crea un DataFrame a partire dalla lista di investimenti
    df = pd.DataFrame(investments)
    
    # Aggiungi il prezzo attuale al DataFrame
    df['prezzo_attuale'] = df['ticker'].apply(lambda x: current_prices.get(x, 0.0))
    
    # Calcoli
    df['Costo Totale'] = df['quantita'] * df['prezzo_acquisto']
    df['Valore Attuale'] = df['quantita'] * df['prezzo_attuale']
    df['Guadagno/Perdita (€)'] = df['Valore Attuale'] - df['Costo Totale']
    
    # Previene la divisione per zero nel calcolo percentuale
    df['% Guadagno/Perdita'] = (
        (df['Guadagno/Perdita (€)'] / df['Costo Totale']) * 100
    ).fillna(0).apply(lambda x: f"{x:.2f}%")

    # Formatta le colonne valutarie
    currency_cols = ['prezzo_acquisto', 'prezzo_attuale', 'Costo Totale', 'Valore Attuale', 'Guadagno/Perdita (€)']
    for col in currency_cols:
        df[col] = df[col].round(2)
    
    return df

def display_results(df):
    """Stampa la tabella dei risultati individuali e il riepilogo globale."""
    
    print("\n" + "="*80)
    print("           ANALISI DEL PORTAFOGLIO DI INVESTIMENTI - PERFORMANCE INDIVIDUALE")
    print("="*80)
    
    # Seleziona e stampa le colonne per la visualizzazione
    display_cols = [
        'nome', 'ticker', 'tipo', 'quantita', 'prezzo_acquisto', 
        'prezzo_attuale', 'Costo Totale', 'Valore Attuale', 
        'Guadagno/Perdita (€)', '% Guadagno/Perdita'
    ]
    print(df[display_cols].to_string(index=False))
    
    # Calcoli globali
    total_invested = df['Costo Totale'].sum()
    total_current_value = df['Valore Attuale'].sum()
    total_gain_loss = df['Guadagno/Perdita (€)'].sum()
    
    # Calcolo percentuale globale (previene divisione per zero)
    if total_invested > 0:
        percent_global_gain_loss = (total_gain_loss / total_invested) * 100
    else:
        percent_global_gain_loss = 0.0
        
    print("\n" + "-"*80)
    print("RIEPILOGO GLOBALE DEL PORTAFOGLIO")
    print("-" * 80)
    print(f"Capitale Totale Investito: € {total_invested:,.2f}")
    print(f"Valore Totale Attuale:     € {total_current_value:,.2f}")
    print(f"Guadagno/Perdita Totale:   € {total_gain_loss:,.2f}")
    print(f"% Performance Globale:       {percent_global_gain_loss:,.2f}%")
    print("-" * 80)
    
    return total_invested, total_gain_loss

def create_and_show_plot(total_invested, total_gain_loss):
    """Genera e mostra un grafico interattivo della performance globale."""
    print("\n--- 3. Generazione e visualizzazione del grafico di performance... ---")
    
    net_value = total_invested + total_gain_loss
    data = {
        'Investito': total_invested,
        'Guadagno Netto': total_gain_loss
    }
    
    # Determina il colore della barra in base al guadagno/perdita
    bar_color = 'green' if total_gain_loss >= 0 else 'red'
    
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # Crea un grafico a barre che mostra il capitale investito e il guadagno/perdita netti
    bars = ax.bar(['Capitale Investito', 'Guadagno/Perdita Netta'], 
                  [total_invested, total_gain_loss], 
                  color=['#1f77b4', bar_color]) # Blu per l'investito, verde/rosso per il risultato
    
    # Aggiungi i valori sopra le barre
    def autolabel(rects, currency):
        for rect in rects:
            height = rect.get_height()
            ax.annotate(f'€{height:,.2f}',
                        xy=(rect.get_x() + rect.get_width() / 2, height),
                        xytext=(0, 3), # Offset verticale di 3 punti
                        textcoords="offset points",
                        ha='center', va='bottom',
                        fontsize=9)

    autolabel(bars, '€')

    ax.set_ylabel('Valore in Euro (€)')
    ax.set_title('Performance Globale del Portafoglio', fontsize=14, fontweight='bold')
    ax.axhline(0, color='grey', linewidth=0.8) # Linea dello zero per riferimento

    # Calcolo della percentuale da mostrare come testo
    if total_invested > 0:
        percent_global = (total_gain_loss / total_invested) * 100
    else:
        percent_global = 0.0
        
    ax.text(0.5, 0.95, f"Performance: {percent_global:,.2f}%", 
            transform=ax.transAxes, 
            fontsize=12, 
            color=bar_color, 
            ha='center', 
            bbox=dict(facecolor='white', alpha=0.8, edgecolor=bar_color))
            
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    # Mostra il grafico in una finestra interattiva
    plt.show() 
    print(f"--- Il grafico è stato mostrato in una finestra interattiva. Chiudi la finestra per terminare lo script. ---")

def main():
    """Funzione principale per l'esecuzione del simulatore."""
    print(">>> Simulatore di Portafoglio Azionario in Python <<<")
    
    # 1. Carica i dati
    investments = load_portfolio(PORTFOLIO_FILE)
    if not investments:
        return

    # 2. Prepara la lista dei ticker
    tickers = [inv['ticker'] for inv in investments]
    
    # 3. Recupera i prezzi attuali
    current_prices = fetch_current_prices(tickers)
    
    # 4. Analizza il portafoglio
    df_results = analyze_portfolio(investments, current_prices)
    
    # 5. Visualizza i risultati
    total_invested, total_gain_loss = display_results(df_results)
    
    # 6. Crea e mostra il grafico
    create_and_show_plot(total_invested, total_gain_loss)
    
    print("\n>>> Simulazione completata con successo! <<<")

if __name__ == "__main__":
    main()