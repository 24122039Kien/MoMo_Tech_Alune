import { HealthBadge } from "@/components/HealthBadge";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center gap-6 px-6 py-16">
      <div className="flex flex-col gap-2">
        <h1 className="text-4xl font-bold tracking-tight">Alune</h1>
        <p className="text-lg text-zinc-600 dark:text-zinc-400">
          Trợ lý tài chính AI cho sinh viên, luôn chứng minh vì sao.
        </p>
      </div>
      <HealthBadge />
      <p className="text-xs text-zinc-500">
        Bản dựng baseline. Dữ liệu mô phỏng, không phải khoản vay thật.
      </p>
    </main>
  );
}
