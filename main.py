import difflib
import os
import random
import time
import unicodedata
from googletrans import Translator
import numpy as np
import scipy.io.wavfile as wav
import sounddevice as sd
import speech_recognition as sr
from wordfreq import top_n_list, zipf_frequency

# Configurações base
duration = 4
sample_rate = 44100
translator = Translator()
recognizer = sr.Recognizer()


def limpar_tela():
    os.system("cls" if os.name == "nt" else "clear")


def carregar_banco_palavras():
    palavras = [w for w in top_n_list("pt", 2000) if w.isalpha() and len(w) >= 3]
    return {
        "fácil": palavras[:400],
        "médio": palavras[400:1000],
        "difícil": palavras[1000:1800],
    }


def remover_acentos(texto):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", texto.lower().strip())
        if unicodedata.category(c) != "Mn"
    )


def normalizar_nivel(entrada, opcoes_validas):
    texto_limpo = remover_acentos(entrada)
    mapa_sem_acento = {remover_acentos(op): op for op in opcoes_validas}

    parecidas = difflib.get_close_matches(
        texto_limpo, list(mapa_sem_acento.keys()), n=1, cutoff=0.3
    )
    if parecidas:
        return mapa_sem_acento[parecidas[0]]
    return texto_limpo


def sortear_palavra_valida(lista_palavras):
    while True:
        word_pt = random.choice(lista_palavras)
        translated = translator.translate(word_pt, src="pt", dest="en")
        correct_en = translated.text.lower().strip()

        if correct_en.startswith("to "):
            correct_en = correct_en[3:].strip()

        if (
            " " not in correct_en
            and zipf_frequency(correct_en, "en") > 2.5
            and correct_en != word_pt.lower()
        ):
            return word_pt, correct_en


def desenhar_painel(level, score, lives_left, combo):
    limpar_tela()
    print("=" * 65)
    print(
        f"🎤 SPEAK & TRANSLATE | Nível: {level.upper()} | 🏆 {score} pts | ❤️ "
        f"{'❤️ ' * lives_left} | 🔥 {combo}x"
    )
    print(
        "⌨️  ATALHOS: [ENTER] Falar | [D] Dica (-5 pts) | [M] Trocar Nível | [S] Sair"
    )
    print("=" * 65)


def exibir_historico(historico_geral):
    limpar_tela()
    print("=" * 65)
    print("📜 HISTÓRICO COMPLETO DAS SUAS RODADAS")
    print("=" * 65)

    if not historico_geral:
        print("\n📭 Você ainda não jogou nenhuma rodada nesta sessão.")
    else:
        print("")
        for item in historico_geral:
            print(f"   {item}")

    print("\n" + "=" * 65)
    input("🔄 Pressione [ENTER] para voltar ao menu...")


words_by_level = carregar_banco_palavras()
encerrar_programa = False
historico_geral = []  # Guarda o histórico de todas as partidas da sessão

# Loop principal do MENU
while not encerrar_programa:
    limpar_tela()
    print(r"""
    ===================================================
      🎤  SPEAK & TRANSLATE - DESAFIO DE PRONÚNCIA  🌍
    ===================================================
    """)
    print("📜 REGRAS: Veja a palavra em português e fale a tradução em inglês!")
    print("❤️  Se cometer 3 erros, a partida acaba e você volta para este menu.\n")

    print("Escolha uma opção:")
    print("  🟢 fácil     (Palavras muito comuns no dia a dia)")
    print("  🟡 médio     (Vocabulário intermediário)")
    print("  🔴 difícil   (Vocabulário avançado)")
    print("  📜 histórico (Ver seu desempenho nas rodadas)")
    print("  🚪 sair      (Encerrar o programa)")

    opcoes = list(words_by_level.keys()) + ["histórico", "sair"]
    escolha = normalizar_nivel(
        input("\n👉 Digite o nível desejado, 'histórico' ou 'sair': "),
        opcoes,
    )

    if escolha == "sair":
        print("\n👋 Obrigado por jogar! Até a próxima!")
        break

    if escolha == "histórico":
        exibir_historico(historico_geral)
        continue

    if escolha not in words_by_level:
        print("❌ Opção inválida! Tente novamente.")
        time.sleep(1.5)
        continue

    level = escolha
    score = 10
    errors = 0
    combo = 0
    rodada = 1
    max_errors = 3
    voltou_menu = False

    # Loop da PARTIDA
    while errors < max_errors:
        lives_left = max_errors - errors
        word_pt, correct_en = sortear_palavra_valida(words_by_level[level])

        desenhar_painel(level, score, lives_left, combo)

        print(f"\n🎯 RODADA {rodada}")
        print(f"🇧🇷 Palavra em Português:  👉  {word_pt.upper()}  👈")

        cmd = input("\n👉 Ação: ").strip().lower()

        if cmd == "s":
            print("\n👋 Encerrando o jogo... Até a próxima!")
            encerrar_programa = True
            break
        elif cmd == "m":
            print("\n🔄 Voltando para o menu de seleção de nível...")
            voltou_menu = True
            time.sleep(1)
            break
        elif cmd == "d":
            if score >= 5:
                score -= 5
                print(
                    f"💡 DICA: A tradução começa com '{correct_en[0].upper()}' e tem"
                    f" {len(correct_en)} letras."
                )
                input("👉 Pressione [ENTER] para gravar...")
            else:
                print("⚠️ Pontos insuficientes para dica (precisa de 5 pts)!")
                input("👉 Pressione [ENTER] para gravar...")

        print(f"🎙️  Fale agora ({duration} segundos)...")
        recording = sd.rec(
            int(duration * sample_rate),
            samplerate=sample_rate,
            channels=1,
            dtype="int16",
        )
        sd.wait()

        wav.write("output.wav", sample_rate, recording)
        print("⏳ Gravação concluída, estou reconhecendo...")

        with sr.AudioFile("output.wav") as source:
            audio = recognizer.record(source)

        try:
            recognized = recognizer.recognize_google(audio, language="en-US")
            recognized = recognized.lower().strip()

            if recognized.startswith("to "):
                recognized = recognized[3:].strip()

            print(f"🗣️  Você disse: '{recognized}'")

            similaridade = difflib.SequenceMatcher(
                None, recognized, correct_en
            ).ratio()
            if recognized == correct_en or similaridade >= 0.85:
                combo += 1
                points_earned = 10 + (combo * 2)
                score += points_earned
                print(f"🎉 ACERTOU! (+{points_earned} pontos)")
                historico_geral.append(
                    f"[{level.upper()}] Rodada {rodada}: ✅ ACERTOU | {word_pt.upper()} ->"
                    f" {correct_en.upper()} (Falou: '{recognized}')"
                )
            else:
                errors += 1
                combo = 0
                print(f"❌ ERROU! A tradução correta era: '{correct_en}'")
                historico_geral.append(
                    f"[{level.upper()}] Rodada {rodada}: ❌ ERROU   | {word_pt.upper()} ->"
                    f" {correct_en.upper()} (Falou: '{recognized}')"
                )

        except sr.UnknownValueError:
            errors += 1
            combo = 0
            print("😕 A fala não pôde ser reconhecida (ruído ou silêncio). (-1 vida)")
            historico_geral.append(
                f"[{level.upper()}] Rodada {rodada}: 🔇 SEM VOZ | {word_pt.upper()} ->"
                f" {correct_en.upper()}"
            )
        except sr.RequestError as e:
            print(f"⚠️ Erro de conexão com o serviço: {e}")
            break

        rodada += 1
        time.sleep(1.5)

    # Tela final da partida
    if not encerrar_programa and not voltou_menu:
        limpar_tela()
        print("=" * 65)
        print("💀 FIM DE JOGO! Você cometeu 3 erros.")
        print(f"📊 PONTUAÇÃO FINAL: {score} pontos")

        if score >= 60:
            print("🌟 Classificação: MESTRE POLIGLOTA!")
        elif score >= 30:
            print("🥈 Classificação: FALANTE CONFIANTE!")
        else:
            print("🥉 Classificação: APRENDIZ DEDICADO!")

        print("=" * 65)
        input("\n🔄 Pressione [ENTER] para voltar ao menu...")
