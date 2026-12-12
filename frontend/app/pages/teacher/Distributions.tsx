import { useEffect, useState } from "react";
import toast from "react-hot-toast";

import {
  createDistribution,
  deleteDistribution,
  fetchDistribution,
  fetchDistributions,
  runDistribution,
  toDistributionListItem,
  updateDistribution,
  type DistributionListItem,
  type DistributionRequest,
  type DistributionResponse,
} from "@/shared/api/distributions";
import { getCurrentUser, type UserResponse } from "@/shared/api/users";
import { DistributionCard } from "@/shared/components/DistributionCard";
import { DistributionDetailsModal } from "@/shared/components/DistributionDetailsModal";
import { DistributionFormModal } from "@/shared/components/DistributionFormModal";
import { PageLayout } from "@/shared/components/Layouts/PageLayout";
import { ButtonUI } from "@/shared/components/UI/ButtonUI";
import { TextUI } from "@/shared/components/UI/TextUI";

export default function Distributions() {
  const [currentUser, setCurrentUser] = useState<UserResponse | null>(null);
  const [distributions, setDistributions] = useState<DistributionListItem[]>(
    [],
  );
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);

  const [showForm, setShowForm] = useState(false);
  const [editingDistribution, setEditingDistribution] =
    useState<DistributionResponse | null>(null);
  const [isCopyMode, setIsCopyMode] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [runningId, setRunningId] = useState<number | null>(null);
  const [viewingDistributionId, setViewingDistributionId] = useState<
    number | null
  >(null);
  const [viewingDistribution, setViewingDistribution] =
    useState<DistributionResponse | null>(null);
  const [isViewLoading, setIsViewLoading] = useState(false);
  const [hasViewError, setHasViewError] = useState(false);

  useEffect(() => {
    let active = true;

    const load = async () => {
      try {
        const [user, distributionsResponse] = await Promise.all([
          getCurrentUser(),
          fetchDistributions(),
        ]);

        if (!active) return;
        setCurrentUser(user);
        setDistributions(distributionsResponse.data);
      } catch {
        if (active) setHasError(true);
      } finally {
        if (active) setIsLoading(false);
      }
    };

    void load();

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const interval = setInterval(() => {
      fetchDistributions()
        .then((response) => setDistributions(response.data))
        .catch(() => {});
    }, 10000);

    return () => clearInterval(interval);
  }, []);

  const closeForm = () => {
    setShowForm(false);
    setEditingDistribution(null);
    setIsCopyMode(false);
  };

  const openCreateForm = () => {
    setEditingDistribution(null);
    setIsCopyMode(false);
    setShowForm(true);
  };

  const openEditForm = async (distribution: DistributionListItem) => {
    try {
      const detail = await fetchDistribution(distribution.id);
      setEditingDistribution(detail);
      setIsCopyMode(false);
      setShowForm(true);
    } catch {
      // Ошибка уже показана через errorValidate
    }
  };

  const openCopyForm = async (distribution: DistributionListItem) => {
    try {
      const detail = await fetchDistribution(distribution.id);
      setEditingDistribution({
        ...detail,
        name: `${detail.name} - копия`,
      });
      setIsCopyMode(true);
      setShowForm(true);
    } catch {
      // Ошибка уже показана через errorValidate
    }
  };

  const handleSubmit = async (payload: DistributionRequest) => {
    setIsSaving(true);
    try {
      if (editingDistribution && !isCopyMode) {
        const updated = await updateDistribution(
          editingDistribution.id,
          payload,
        );
        setDistributions((prev) =>
          prev.map((item) =>
            item.id === updated.id ? toDistributionListItem(updated) : item,
          ),
        );
        toast.success("Распределение обновлено");
      } else {
        const created = await createDistribution(payload);
        setDistributions((prev) => [toDistributionListItem(created), ...prev]);
        toast.success(
          isCopyMode ? "Копия распределения создана" : "Распределение создано",
        );
      }

      closeForm();
    } catch {
      return;
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async (distribution: DistributionListItem) => {
    try {
      await deleteDistribution(distribution.id);
      setDistributions((prev) =>
        prev.filter((item) => item.id !== distribution.id),
      );
      toast.success("Распределение удалено");
    } catch {
      return;
    }
  };

  const handleView = async (distribution: DistributionListItem) => {
    setViewingDistributionId(distribution.id);
    setViewingDistribution(null);
    setIsViewLoading(true);
    setHasViewError(false);
    try {
      const fresh = await fetchDistribution(distribution.id);
      setViewingDistribution(fresh);
      setDistributions((prev) =>
        prev.map((item) =>
          item.id === fresh.id ? toDistributionListItem(fresh) : item,
        ),
      );
    } catch {
      setHasViewError(true);
    } finally {
      setIsViewLoading(false);
    }
  };

  const handleRun = async (distribution: DistributionListItem) => {
    setRunningId(distribution.id);
    try {
      const updated = await runDistribution(distribution.id);
      setDistributions((prev) =>
        prev.map((item) =>
          item.id === updated.id ? toDistributionListItem(updated) : item,
        ),
      );
      toast.success("Распределение отправлено в очередь");
    } catch {
      return;
    } finally {
      setRunningId(null);
    }
  };

  return (
    <PageLayout title="Распределения">
      <div className="grid grid-cols-2 items-center justify-between mb-4">
        <TextUI variant="header">Распределения ({distributions.length})</TextUI>

        <ButtonUI onClick={openCreateForm}>Создать распределение</ButtonUI>
      </div>

      {isLoading ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Загрузка...</TextUI>
        </div>
      ) : hasError ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Не удалось загрузить распределения</TextUI>
        </div>
      ) : distributions.length === 0 ? (
        <div className="bg-white border border-gray-300 text-center">
          <TextUI variant="desc">Распределений пока нет</TextUI>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {distributions.map((distribution) => (
            <DistributionCard
              key={distribution.id}
              distribution={distribution}
              isRunning={runningId === distribution.id}
              onEdit={openEditForm}
              onView={handleView}
              onDelete={handleDelete}
              onRun={handleRun}
              onCopy={openCopyForm}
            />
          ))}
        </div>
      )}

      {showForm && (
        <DistributionFormModal
          distribution={editingDistribution}
          isCopy={isCopyMode}
          currentUser={currentUser}
          isSaving={isSaving}
          onSubmit={handleSubmit}
          onClose={closeForm}
        />
      )}

      {viewingDistributionId !== null && (
        <DistributionDetailsModal
          distribution={viewingDistribution}
          isLoading={isViewLoading}
          hasError={hasViewError}
          onClose={() => {
            setViewingDistributionId(null);
            setViewingDistribution(null);
            setHasViewError(false);
          }}
        />
      )}
    </PageLayout>
  );
}
