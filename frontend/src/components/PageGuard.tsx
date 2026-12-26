import { Component, type PropsWithChildren } from 'react';
import { StateNotice } from './StateNotice';

/** A fault in one page shows a message there. Without it React takes down the whole site and leaves an empty screen. */
export class PageGuard extends Component<PropsWithChildren<{ page: string }>, { failed: boolean }> {
  override state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  override componentDidUpdate(before: { page: string }) {
    if (this.state.failed && before.page !== this.props.page) this.setState({ failed: false });
  }

  override render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="page-stack page-guard">
        <StateNotice state="failed" title="Sidan kunde inte visas" detail="Något gick fel hos oss. Ladda om sidan, eller välj en annan i menyn." />
        <button type="button" className="bet-more" onClick={() => window.location.reload()}>Ladda om</button>
      </div>
    );
  }
}
