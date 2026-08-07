import { Notice } from '@/components/notice';

export default function NotFound() {
  return (
    <Notice
      title="Not here"
      detail="That page does not exist, or it belongs to an organisation you are not in."
      action={{ label: 'Go back', href: '/' }}
    />
  );
}
