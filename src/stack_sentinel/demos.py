import argparse


# ---------- runner ----------

def main():
    p = argparse.ArgumentParser(description="Demos do curso IA para DEVs")
    p.add_argument("--aula", type=int, required=True)
    p.add_argument("--demo", type=int, required=True)
    p.add_argument("--tenant", default="acme")
    args = p.parse_args()

    demos = {
        # (5, 1), (5, 2) e (5, 3) sao adicionados nos prompts seguintes
    }
    fn = demos.get((args.aula, args.demo))
    if fn is None:
        print(f"demo nao encontrada: aula={args.aula} demo={args.demo}")
        return
    fn()


if __name__ == "__main__":
    main()
