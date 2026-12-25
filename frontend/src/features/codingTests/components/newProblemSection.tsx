'use client';

import { useRouter } from 'next/navigation';
import { toast } from 'sonner';

import { useRunChecks } from '../api/hooks/useRunChecks';
import { useSaveProblem } from '../api/hooks/useSaveProblem';
import { ProblemForm } from './problemForm';

const INPUT_NAME = 'Input';

export function NewProblemSection() {
  const router = useRouter();
  const runChecks = useRunChecks();
  const saveProblem = useSaveProblem();

  return (
    <ProblemForm
      isNew
      inputName={INPUT_NAME}
      inputHint="Write each input the way the code receives it, such as [1, 2, 3]."
      defaultValues={{
        name: '',
        statement: '',
        level: 'medium',
        topic: 'Arrays',
        minutes: '15',
        modelAnswer: '',
        checks: [{ input: '', expected: '', isVisible: true }],
      }}
      isRunning={runChecks.isPending}
      onRunChecks={({ modelAnswer, checks }) => runChecks.mutateAsync({ inputName: INPUT_NAME, modelAnswer, checks })}
      onSubmit={async (input) => {
        await saveProblem.mutateAsync({ input });
        toast.success('Problem saved.');
        router.push('/templates/coding');
      }}
    />
  );
}
