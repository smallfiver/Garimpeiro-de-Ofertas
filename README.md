# Garimpeiro de Ofertas

Skill do Claude Code que acha ofertas de VSL **que já vendem** na Biblioteca de Anúncios da Meta.
Escolhe o nicho, busca com palavras tiradas de VSLs reais, conta anúncios e dias no ar por domínio,
confere o player da VSL e o checkout, dá nota pelas regras do método e baixa os criativos.

## Começando do zero (Windows 10 ou 11)

1. **Conta Claude paga:** crie em [claude.ai](https://claude.ai) e assine o **Pro** ou o **Max**. O plano grátis não roda o Claude Code.
2. **Abra o PowerShell:** tecla Windows, digite `PowerShell`, clique em **Windows PowerShell**.
3. **Cole e aperte Enter:**

   ```powershell
   irm https://raw.githubusercontent.com/smallfiver/Garimpeiro-de-Ofertas/master/instalar-do-zero.ps1 | iex
   ```

   Se o Windows perguntar "Deseja permitir alterações?", clique **Sim**. Espere **"== Tudo pronto =="**.
   Deu erro? Feche, abra o PowerShell de novo e cole o mesmo comando.
4. **Feche e abra o PowerShell** (obrigatório), digite `claude` e entre com a sua conta.
5. **Teste:** peça `garimpar ofertas de memória no BR` ou cole um link da Biblioteca de Anúncios.

## O que ele entrega

Uma pasta `garimpo/` onde você rodou o Claude:
- `ofertas.csv`: a planilha das candidatas (domínio, anúncios, dias no ar, nota, VSL, checkout).
- `historico.csv`: radar de escala (quem está crescendo).
- `radar-nichos.csv`: comparação dos nichos.
- `criativos/<domínio>/`: os criativos baixados.

## Regras do método

- Só entra oferta com **VSL** em player de VSL (VTurb, Panda, SmartPlayer, Vidalytics, ScaleUp).
- Sem expert real (ou com expert feito por IA).
- Poucos criativos e mais de 16 dias no ar = sinal forte. Muitos criativos e menos de 10 dias = só teste.
- Tráfego dos últimos 3 meses: acima de 30 mil é bom, acima de 100 mil é excelente.
- Sinal de anúncio é **indício**, não prova de lucro.

## Atualizar

Cole o mesmo comando do passo 3.
