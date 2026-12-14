import { useEffect, useId, useRef } from 'react';

/**
 * Use a native modal for focus containment and Escape. Restore the opening control when possible.
 */
export default function ActionDialog({ title, children, onCancel }) {
  const ref = useRef(null);
  const titleId = useId();
  useEffect(() => {
    const openingControl = document.activeElement;
    const dialog = ref.current;
    dialog.showModal();
    return () => {
      dialog.close();
      if (openingControl?.isConnected) openingControl.focus();
    };
  }, []);

  return (
    <dialog
      className="action-dialog"
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        onCancel();
      }}
    >
      <h2 id={titleId}>{title}</h2>
      {children}
    </dialog>
  );
}
